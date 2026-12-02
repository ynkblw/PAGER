"""Baut aus Workflow + Antworten einen vollständigen, in sich geschlossenen Prompt.

Der Prompt besteht aus
1. der gerenderten Prompt-Vorlage (Jinja2) und
2. automatisch angehängten Dateiinhalten („Anhänge“),
sodass er 1:1 in Copilot Chat eingefügt werden kann – ohne Zugriff auf lokale Dateien.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from jinja2 import ChainableUndefined, Environment

from pager.core.extract import extract_text
from pager.core.workflow import Step, Workflow, agent_display, as_list

INPUT_DIR = "eingaben"
FIXED_KEY = "_fest"  # Unterordner in eingaben/ für die festen Dateien des Workflows (keine Frage-ID möglich)
FIXED_LABEL = "Feste Unterlagen"
HELPER_DIR = "hilfsdateien"  # Skripte und Zwischenstände des Agenten (nie angezeigt)
MAX_ATTACHMENT_CHARS = 40_000  # je Datei
LONG_PROMPT_CHARS = 100_000  # ab hier warnen (Chat-Eingaben sind begrenzt)

_env = Environment(undefined=ChainableUndefined, trim_blocks=True, lstrip_blocks=True)

DEFAULT_PROMPT = """\
# Aufgabe: {{ workflow.name }}

{{ workflow.description }}

## Angaben
{{ antworten_tabelle }}
{% if dateien_liste %}

## Unterlagen
{{ dateien_liste }}
Die Inhalte der Unterlagen findest du unten im Abschnitt „Anhänge“.
{% endif %}
{% for a in agent.values() if a.antwort %}

## Ergebnis aus „{{ a.titel }}“
{{ a.antwort }}
{% endfor %}

## Antwort
Antworte auf Deutsch als gut strukturierter Bericht in Markdown.
Kennzeichne Annahmen und offene Punkte deutlich.
"""


FILES_ONLY_INSTRUCTIONS = """\

## Rückgabe: nur Dateien (verbindlich)
Das Ergebnis dieses Auftrags sind ausschließlich Dateien. Der Nutzer sieht deine Antworten im Chat
nicht – er bekommt nur die Dateien aus dem Ergebnisordner angezeigt.

Ergebnisordner: `{folder}`

1. Speichere jede fertige Ergebnisdatei (z. B. PDF, Bild, Word, Excel) direkt im Ergebnisordner.
   Ist das Ergebnis reiner Text, speichere ihn als Markdown-Datei (.md) im Ergebnisordner.
2. Hilfsdateien (Skripte wie make_pdf.py, Zwischenstände, virtuelle Umgebungen) gehören nicht in den
   Ergebnisordner. Lege sie im Ordner `{helpers}` ab.
3. Arbeite selbstständig bis zum Ende, ohne nachzufragen, ob du speichern sollst. Wähle den
   einfachsten Weg, der zuverlässig funktioniert.
4. Prüfe zum Schluss, dass alle Dateien im Ergebnisordner liegen und vollständig sind.
5. Antworte im Chat zum Schluss nur mit den Namen der erstellten Dateien.
"""

FILES_INSTRUCTIONS = """\

## Dateien
Falls du Dateien als Ergebnis erstellst (z. B. PDF, Bilder, Tabellen), speichere die fertigen Dateien
im Ordner `{folder}`. PAGER bietet sie dem Nutzer dort zum Speichern an. Hilfsdateien wie Skripte
gehören nicht in diesen Ordner, sondern nach `{helpers}`. Fasse dein Ergebnis zusätzlich im Chat zusammen.
"""


def output_instructions(workflow: Workflow, folder: Path | str) -> str:
    """Fester Prompt-Teil: wohin der Agent Ergebnis-Dateien legt (bei „nur Dateien“ verbindlich)."""
    template = FILES_ONLY_INSTRUCTIONS if workflow.result_mode == "files" else FILES_INSTRUCTIONS
    helpers = Path(str(folder)).parent / HELPER_DIR  # neben dem Ergebnisordner
    return template.format(folder=folder, helpers=helpers).rstrip()


@dataclass
class Attachment:
    number: int
    question: str  # Beschriftung der Datei-Frage
    name: str
    rel: str  # Pfad im Arbeitsordner
    source: Path
    text: str | None = None  # None = nicht einbettbar → im Chat manuell anhängen
    truncated: bool = False
    error: str = ""
    # Große PDF, die ein Hilfs-Agent vorab in Markdown-Teile zerlegt hat: [(Pfad im Arbeitsordner, Seiten)]
    parts: list[tuple[str, str]] = field(default_factory=list)
    pages: int = 0

    @property
    def embedded(self) -> bool:
        return self.text is not None

    @property
    def split(self) -> bool:
        return bool(self.parts)


def file_label(workflow: Workflow, key: str) -> str:
    """Beschriftung einer Datei-Gruppe: Fragetext bzw. „Feste Unterlagen“."""
    return FIXED_LABEL if key == FIXED_KEY else workflow.question(key).label


def file_targets(workflow: Workflow, answers: dict[str, Any],
                 fixed: bool = True) -> dict[str, list[tuple[Path, str]]]:
    """Zielpfade der Dateien im Arbeitsordner: ``{frage_id: [(quelle, rel_pfad)]}``.

    Mit ``fixed`` kommen die festen Dateien des Workflows unter dem Schlüssel ``_fest`` dazu
    (nur vorhandene – fehlende meldet :func:`missing_fixed_files`)."""
    groups = [(q.id, as_list(answers.get(q.id))) for q in workflow.questions if q.type in ("file", "files")]
    if fixed:
        groups.append((FIXED_KEY, [p for p in workflow.fixed_file_paths() if p.is_file()]))
    result: dict[str, list[tuple[Path, str]]] = {}
    for key, sources in groups:
        used: set[str] = set()
        targets = []
        for src in sources:
            src = Path(src)
            name, n = src.name, 2
            while name.lower() in used:
                name = f"{src.stem}_{n}{src.suffix}"
                n += 1
            used.add(name.lower())
            targets.append((src, f"{INPUT_DIR}/{key}/{name}"))
        if targets:
            result[key] = targets
    return result


def missing_fixed_files(workflow: Workflow) -> list[Path]:
    """Feste Dateien des Workflows, die es (z. B. nach dem Verschieben) nicht mehr gibt."""
    return [p for p in workflow.fixed_file_paths() if not p.is_file()]


def collect_attachments(workflow: Workflow, answers: dict[str, Any], read: bool = True,
                        split: dict[str, tuple[int, list[tuple[str, str]]]] | None = None) -> list[Attachment]:
    """Sammelt alle Dateien der sichtbaren Antworten und die festen Dateien; mit ``read`` wird der
    Inhalt extrahiert. ``split``: zerlegte große PDFs ``{rel_pfad: (seiten, [(teil, seiten)])}`` –
    sie werden nicht eingebettet, der Prompt verweist auf ihre Markdown-Teile."""
    attachments = []
    for qid, targets in file_targets(workflow, workflow.visible_answers(answers)).items():
        label = file_label(workflow, qid)
        for src, rel in targets:
            att = Attachment(len(attachments) + 1, label, src.name, rel, src)
            if split and rel in split:
                att.pages, att.parts = split[rel][0], list(split[rel][1])
            elif not read:
                att.text = f"‹Inhalt von {src.name}›"
            else:
                try:
                    text = extract_text(src)
                except Exception as exc:  # noqa: BLE001 – defekte Datei soll den Lauf nicht stoppen
                    text, att.error = None, str(exc)
                if text is not None and len(text) > MAX_ATTACHMENT_CHARS:
                    text, att.truncated = text[:MAX_ATTACHMENT_CHARS], True
                att.text = text
            attachments.append(att)
    return attachments


def build_context(workflow: Workflow, answers: dict[str, Any], attachments: list[Attachment]) -> dict[str, Any]:
    visible = workflow.visible_answers(answers)
    rows = ["| Frage | Antwort |", "|---|---|"]
    for q in workflow.questions:
        if q.id in visible and q.type not in ("file", "files"):
            rows.append(f"| {q.label} | {q.display(visible[q.id]).replace('|', '/')} |")

    agent = {}
    for step in workflow.agent_steps:
        value = visible.get(step.id) if isinstance(visible.get(step.id), dict) else {}
        agent[step.id] = {"titel": step.title, "antwort": value.get("antwort", ""),
                          "verlauf": value.get("verlauf", ""), "nachrichten": value.get("nachrichten", 0)}

    paths = [f"- {file_label(workflow, qid)}: {rel}"
             for qid, targets in file_targets(workflow, visible).items() for _, rel in targets]

    lines, files = [], {}
    for att in attachments:
        if att.split:
            where = f"Anhang {att.number}, zerlegt in {len(att.parts)} Markdown-Teile"
        else:
            where = f"Anhang {att.number}" if att.embedded else "wird separat im Chat angehängt"
        lines.append(f"- {att.question}: {att.name} ({where})")
        qid = att.rel.split("/")[1]
        files.setdefault(qid, []).append({"name": att.name, "anhang": att.number if att.embedded else None})

    return {
        "workflow": workflow,
        "answers": visible,
        "anzeige": {**{q.id: q.display(visible.get(q.id)) for q in workflow.questions},
                    **{s.id: agent_display(visible.get(s.id)) for s in workflow.agent_steps}},
        "dateien": files,
        "antworten_tabelle": "\n".join(rows),
        "dateien_liste": "\n".join(lines),
        "dateien_pfade": "\n".join(paths),
        "agent": agent,
        "heute": dt.date.today().strftime("%d.%m.%Y"),
    }


def _fence(text: str) -> str:
    fence = "````"
    while fence in text:
        fence += "`"
    return fence


def render_attachments(attachments: list[Attachment]) -> str:
    manual = [a for a in attachments if not a.embedded and not a.split]
    if not attachments:
        return ""
    parts = ["\n---\n\n## Anhänge"]
    for a in attachments:
        if a.split:
            files = "\n".join(f"- `{rel}` (Seiten {pages})" for rel, pages in a.parts)
            parts.append(
                f"\n### Anhang {a.number}: {a.name} ({a.question})\n"
                f"Diese PDF hat {a.pages} Seiten. Sie wurde vorab vollständig und ohne Auslassungen in "
                f"{len(a.parts)} Markdown-Dateien zerlegt (Pfade im Arbeitsordner). Lies alle Teile vollständig, "
                f"bevor du antwortest, und nenne bei Aussagen die Seiten:\n{files}")
            continue
        if not a.embedded:
            continue
        fence = _fence(a.text)
        note = f"\n_(gekürzt auf {MAX_ATTACHMENT_CHARS:,} Zeichen)_".replace(",", ".") if a.truncated else ""
        parts.append(f"\n### Anhang {a.number}: {a.name} ({a.question})\n{fence}\n{a.text.strip()}\n{fence}{note}")
    if manual:
        names = ", ".join(a.name for a in manual)
        parts.append(f"\nFolgende Dateien werden separat im Chat angehängt: {names}")
    return "\n".join(parts) + "\n"


def prepare_prompt(workflow: Workflow, answers: dict[str, Any], read_files: bool = True,
                   output_dir: Path | str | None = None,
                   split: dict[str, tuple[int, list[tuple[str, str]]]] | None = None,
                   ) -> tuple[str, list[Attachment]]:
    """Vollständiger Prompt (Vorlage + Anhänge) und die Liste der Anhänge.

    ``output_dir``: Ergebnisordner im Arbeitsordner des Laufs. Ist er angegeben (Agent-Läufe), endet
    der Prompt mit festen Anweisungen, wo Ergebnis-Dateien hingehören. Copilot Chat: ``None``.
    ``split``: vorab zerlegte große PDFs (siehe ``core/pdfsplit.py``).
    """
    attachments = collect_attachments(workflow, answers, read=read_files, split=split)
    template = workflow.prompt.strip() or DEFAULT_PROMPT
    body = _env.from_string(template).render(**build_context(workflow, answers, attachments)).strip()
    if output_dir is not None:
        body += "\n" + output_instructions(workflow, output_dir)
    return body + "\n" + render_attachments(attachments), attachments


def render_prompt(workflow: Workflow, answers: dict[str, Any], read_files: bool = True,
                  output_dir: Path | str | None = None) -> str:
    return prepare_prompt(workflow, answers, read_files, output_dir)[0]


def completion_summary(workflow: Workflow, answers: dict[str, Any]) -> str:
    """Abschluss ohne Auftrag an den Agenten: Angaben und Gespräche der Agent-Fenster als Markdown."""
    ctx = build_context(workflow, answers, [])
    parts = [f"# {workflow.name}"]
    if len(ctx["antworten_tabelle"].splitlines()) > 2:
        parts.append(f"## Angaben\n{ctx['antworten_tabelle']}")
    if ctx["dateien_pfade"]:
        parts.append(f"## Unterlagen\n{ctx['dateien_pfade']}")
    for a in ctx["agent"].values():
        if a["verlauf"] or a["antwort"]:
            parts.append(f"## {a['titel']}\n{a['verlauf'] or a['antwort']}")
    return "\n\n".join(parts) + "\n"


def render_agent_prompt(workflow: Workflow, step: Step, answers: dict[str, Any]) -> str:
    """Startnachricht eines Agent-Fensters. Dateien liegen im Arbeitsordner (``{{ dateien_pfade }}``)."""
    template = (step.agent.prompt if step.agent else "").strip()
    if not template:
        return ""
    attachments = collect_attachments(workflow, answers, read=False)
    return _env.from_string(template).render(**build_context(workflow, answers, attachments)).strip()
