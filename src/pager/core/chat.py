"""Freier Chat mit dem KI-Agenten: Arbeitsordner, Anhänge und Hinweise für den Agenten.

Jeder Chat hat einen eigenen Ordner (``<Datenordner>/chats/<Zeitstempel>/``). Dort arbeitet der Agent,
dort liegen die Anhänge (``anhaenge/``) und der Verlauf (``chat.json`` für den Chat-Verlauf in PAGER,
``chat.md`` zum Lesen). Frühere Chats lassen sich wieder öffnen und fortsetzen: Der Agent bekommt dann
mit der ersten neuen Nachricht den bisherigen Verlauf (:func:`resume_prompt`). Wie bei Workflow-Läufen bekommt
der Agent die mitgelieferten und eigenen Skills (darunter „pager-hilfe“ für alle Fragen zu PAGER),
auf Wunsch die Lessons-Learned-Bibliothek und einen kurzen Hinweis, wer er ist.
"""

from __future__ import annotations

import datetime as dt
import json
import shutil
from dataclasses import dataclass, field
from pathlib import Path

from pager.core import instructions, skills

ATTACH_DIR = "anhaenge"
TRANSCRIPT_FILE = "chat.md"
HISTORY_FILE = "chat.json"
RESUME_MAX_CHARS = 40_000  # so viel bisheriger Verlauf geht beim Fortsetzen an den Agenten

CHAT_INSTRUCTIONS = """\
## Chat in PAGER

Du bist der Assistent im Chat der Desktop-App PAGER. Der Nutzer chattet frei mit dir.
- Antworte auf Deutsch, klar und knapp, in Markdown.
- Bei jeder Frage zu PAGER selbst (Bedienung, Einstellungen, Workflows, Agent-Fenster, Lessons Learned,
  Fehlermeldungen, Technik) nutze den Skill `pager-hilfe` und antworte auf dessen Grundlage.
- Angehängte Dateien liegen im Ordner `anhaenge/` dieses Arbeitsordners. Lies sie mit deinen Werkzeugen.
- Ist eine Anfrage unklar, frag nach (bei Auswahlmöglichkeiten gern als Rückfrage mit Optionen).
- Dateien, die du für den Nutzer erstellst, legst du im Ordner `ergebnisse/` ab und nennst sie in der Antwort.
"""


@dataclass
class ChatWorkspace:
    root: Path
    attachments: list[Path] = field(default_factory=list)
    # Nachrichten: {"role": "du" | "agent", "text": str, "attachments": [rel], "at": iso}
    messages: list[dict] = field(default_factory=list)
    created: str = ""

    @classmethod
    def load(cls, root: Path) -> "ChatWorkspace":
        """Früheren Chat öffnen (Verlauf aus ``chat.json``)."""
        data = _read_json(root / HISTORY_FILE)
        ws = cls(root, messages=[m for m in data.get("messages") or [] if isinstance(m, dict)],
                 created=data.get("created", ""))
        attach = root / ATTACH_DIR
        ws.attachments = sorted(attach.iterdir()) if attach.is_dir() else []
        return ws

    @property
    def title(self) -> str:
        return chat_title(self.messages)

    def add_message(self, role: str, text: str, attachments: list[str] | None = None) -> None:
        self.messages.append({"role": role, "text": text, "attachments": list(attachments or []),
                              "at": dt.datetime.now().isoformat(timespec="seconds")})

    def save_history(self) -> None:
        """Schreibt ``chat.json`` (Verlauf in PAGER) und ``chat.md`` (zum Lesen)."""
        if not self.messages:
            return
        now = dt.datetime.now().isoformat(timespec="seconds")
        self.created = self.created or self.messages[0].get("at") or now
        data = {"title": self.title, "created": self.created, "updated": now, "messages": self.messages}
        (self.root / HISTORY_FILE).write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        self.save_transcript(transcript_markdown(self.messages))

    @classmethod
    def create(cls, base: Path) -> "ChatWorkspace":
        stamp = dt.datetime.now().strftime("%Y-%m-%d_%H%M%S")
        root, n = base / stamp, 2
        while root.exists():
            root = base / f"{stamp}_{n}"
            n += 1
        root.mkdir(parents=True)
        return cls(root)

    def provision(self, lessons: bool) -> list[str]:
        """Skills, Hinweise und (optional) Lessons Learned bereitstellen. Liefert Fehlermeldungen."""
        problems = skills.install(skills.for_agent(), self.root)
        try:
            instructions.write(self.root, "pager-chat", CHAT_INSTRUCTIONS)
        except OSError as exc:
            problems.append(f"Hinweise für den Agenten konnten nicht geschrieben werden: {exc}")
        if lessons:
            from pager.lessons import provision as lessons_provision

            problems += lessons_provision.install(self.root)
        return problems

    def add_attachments(self, paths: list[str | Path]) -> list[str]:
        """Kopiert Dateien nach ``anhaenge/`` und liefert ihre Pfade relativ zum Arbeitsordner."""
        target = self.root / ATTACH_DIR
        target.mkdir(exist_ok=True)
        rel = []
        for raw in paths:
            src = Path(raw)
            if not src.is_file():
                continue
            dest, n = target / src.name, 2
            while dest.exists():
                dest = target / f"{src.stem}_{n}{src.suffix}"
                n += 1
            shutil.copy2(src, dest)
            self.attachments.append(dest)
            rel.append(dest.relative_to(self.root).as_posix())
        return rel

    def save_transcript(self, markdown: str) -> None:
        (self.root / TRANSCRIPT_FILE).write_text(markdown, encoding="utf-8")


@dataclass
class ChatSummary:
    root: Path
    title: str
    updated: str
    count: int

    @property
    def when(self) -> str:
        try:
            stamp = dt.datetime.fromisoformat(self.updated)
        except ValueError:
            return ""
        today = dt.date.today()
        if stamp.date() == today:
            return f"Heute, {stamp:%H:%M}"
        if stamp.date() == today - dt.timedelta(days=1):
            return f"Gestern, {stamp:%H:%M}"
        return f"{stamp:%d.%m.%Y}"


def list_chats(base: Path) -> list[ChatSummary]:
    """Alle gespeicherten Chats, der zuletzt geänderte zuerst (ohne leere Chats)."""
    if not base.is_dir():
        return []
    chats = []
    for folder in base.iterdir():
        data = _read_json(folder / HISTORY_FILE) if folder.is_dir() else {}
        messages = data.get("messages") or []
        if messages:
            chats.append(ChatSummary(folder, data.get("title") or chat_title(messages),
                                     data.get("updated") or data.get("created") or "", len(messages)))
    return sorted(chats, key=lambda c: c.updated, reverse=True)


def delete_chat(root: Path, base: Path) -> None:
    """Löscht einen Chat-Ordner (nur innerhalb des Chat-Ordners von PAGER)."""
    root, base = root.resolve(), base.resolve()
    if root.parent != base:
        raise ValueError(f"Kein Chat-Ordner: {root}")
    shutil.rmtree(root)


def chat_title(messages: list[dict]) -> str:
    for m in messages:
        if m.get("role") == "du":
            text = " ".join(str(m.get("text") or "").split())
            if not text and m.get("attachments"):
                text = "📎 " + ", ".join(Path(a).name for a in m["attachments"])
            if text:
                return text if len(text) <= 60 else text[:59].rstrip() + "…"
    return "Neuer Chat"


def transcript_markdown(messages: list[dict]) -> str:
    parts = []
    for m in messages:
        who = "**Du:**" if m.get("role") == "du" else "**Agent:**"
        files = "".join(f"\n\n📎 `{a}`" for a in m.get("attachments") or [])
        parts.append(f"{who}\n\n{str(m.get('text') or '').strip()}{files}")
    return "\n\n---\n\n".join(parts)


def resume_prompt(messages: list[dict], prompt: str, limit: int = RESUME_MAX_CHARS) -> str:
    """Erste Nachricht nach dem Wiederöffnen: bisheriger Verlauf (gekürzt von vorn) + neue Nachricht."""
    history = transcript_markdown(messages)
    if len(history) > limit:
        history = "… (ältere Nachrichten gekürzt)\n\n" + history[-limit:]
    return ("Wir setzen einen früheren Chat fort. Bisheriger Verlauf zur Erinnerung "
            "(Anhänge liegen weiterhin im Arbeitsordner):\n\n"
            f"<bisheriger_verlauf>\n{history}\n</bisheriger_verlauf>\n\n"
            f"Neue Nachricht:\n\n{prompt}")


def _read_json(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def compose_prompt(text: str, attachments: list[str]) -> str:
    """Nachricht an den Agenten: Text des Nutzers plus Liste der Anhänge (Pfade im Arbeitsordner)."""
    text = text.strip()
    if not attachments:
        return text
    files = "\n".join(f"- `{a}`" for a in attachments)
    return f"{text}\n\nAngehängte Dateien (im Arbeitsordner, bitte lesen):\n{files}".strip()
