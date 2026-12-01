"""Hinweise für den Agenten im Arbeitsordner: ``.claude/CLAUDE.md`` (Claude Code) und
``.github/copilot-instructions.md`` (GitHub Copilot CLI).

Mehrere Teile von PAGER (Lessons Learned, Chat …) schreiben je einen markierten Abschnitt
(``<!-- <name>:start -->`` … ``<!-- <name>:end -->``). Ein erneutes Schreiben ersetzt nur diesen
Abschnitt, übriger Inhalt bleibt erhalten.
"""

from __future__ import annotations

from pathlib import Path

FILES = (Path(".claude") / "CLAUDE.md", Path(".github") / "copilot-instructions.md")


def merge_block(path: Path, name: str, text: str) -> None:
    start, end = f"<!-- {name}:start -->", f"<!-- {name}:end -->"
    block = f"{start}\n{text.strip()}\n{end}\n"
    current = path.read_text(encoding="utf-8") if path.exists() else ""
    if start in current and end in current:
        head, rest = current.split(start, 1)
        tail = rest.split(end, 1)[1].lstrip("\n")
        current = head + block + tail
    else:
        current = (current.rstrip() + "\n\n" if current.strip() else "") + block
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(current, encoding="utf-8")


def write(workspace: Path, name: str, text: str) -> None:
    """Schreibt den Abschnitt ``name`` in beide Hinweisdateien des Arbeitsordners."""
    for rel in FILES:
        merge_block(workspace / rel, name, text)
