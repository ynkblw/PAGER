"""Freier Chat mit dem KI-Agenten: Arbeitsordner, Anhänge und Hinweise für den Agenten.

Jeder Chat hat einen eigenen Ordner (``<Datenordner>/chats/<Zeitstempel>/``). Dort arbeitet der Agent,
dort liegen die Anhänge (``anhaenge/``) und der Verlauf (``chat.md``). Wie bei Workflow-Läufen bekommt
der Agent die mitgelieferten und eigenen Skills (darunter „pager-hilfe“ für alle Fragen zu PAGER),
auf Wunsch die Lessons-Learned-Bibliothek und einen kurzen Hinweis, wer er ist.
"""

from __future__ import annotations

import datetime as dt
import shutil
from dataclasses import dataclass, field
from pathlib import Path

from pager.core import instructions, skills

ATTACH_DIR = "anhaenge"
TRANSCRIPT_FILE = "chat.md"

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


def compose_prompt(text: str, attachments: list[str]) -> str:
    """Nachricht an den Agenten: Text des Nutzers plus Liste der Anhänge (Pfade im Arbeitsordner)."""
    text = text.strip()
    if not attachments:
        return text
    files = "\n".join(f"- `{a}`" for a in attachments)
    return f"{text}\n\nAngehängte Dateien (im Arbeitsordner, bitte lesen):\n{files}".strip()
