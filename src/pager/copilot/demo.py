"""Demo-Backend: simuliert Copilot, damit die Oberfläche ohne Copilot erprobt werden kann."""

from __future__ import annotations

import random
import re
import threading
from collections.abc import Iterator

from pager.agent.events import ToolCall
from pager.copilot.base import Backend, BackendStatus, RunCancelled, RunHandle, RunRequest
from pager.core.workspace import OUTPUT_DIR


class DemoBackend(Backend):
    key = "demo"

    def check(self) -> BackendStatus:
        return BackendStatus(True, "Demo-Modus – es wird kein Copilot aufgerufen")

    def start(self, request: RunRequest) -> RunHandle:
        report = _report(request)
        if request.result_files:  # wie ein Agent: Ergebnis als Datei im Ergebnisordner
            folder = request.workspace / OUTPUT_DIR
            folder.mkdir(exist_ok=True)
            (folder / "demo-ergebnis.md").write_text(report, encoding="utf-8")
            return _DemoRun("Ich habe das Ergebnis als Datei demo-ergebnis.md abgelegt.",
                            f"Write {OUTPUT_DIR}/demo-ergebnis.md")
        return _DemoRun(report)


class _DemoRun(RunHandle):
    def __init__(self, text: str, write: str = ""):
        self.text = text
        self.write = write
        self._cancel = threading.Event()

    def stream(self) -> Iterator[str]:
        self.log("Demo-Modus: Antwort wird simuliert")
        self.raw("out", "$ demo --prompt prompt.md")
        self._step("d1", "Read prompt.md", "read")
        if self._cancel.wait(1.2):  # "Copilot denkt nach"
            raise RunCancelled()
        self._step("d1", "", "read", "completed")
        if self.write:
            self._step("d2", self.write, "edit", "completed")
        for token in re.findall(r"\S+\s*|\s+", self.text):
            if self._cancel.wait(random.uniform(0.004, 0.02)):
                raise RunCancelled()
            self.raw("stdout", token)
            yield token

    def _step(self, tool_id: str, title: str, kind: str, status: str = "") -> None:
        if self.activity_handler:
            self.activity_handler(ToolCall(tool_id, title, kind, status, update=not title))

    def cancel(self) -> None:
        self._cancel.set()


def _report(request: RunRequest) -> str:
    rows = "\n".join(f"| {q} | {a.replace('|', '/')} |" for q, a in request.display)
    filled = sum(1 for _, a in request.display if a != "–")
    return f"""\
> ⚠️ **Demo-Ergebnis** – erzeugt ohne Copilot. Hier erscheint später die Antwort von Copilot.

# {request.workflow_name}

## Zusammenfassung
Copilot hätte den Prompt aus `{request.prompt_file}` mit **{filled} ausgefüllten Angaben**
bearbeitet.

## Übergebene Angaben

| Angabe | Wert |
|---|---|
{rows}

## So geht es weiter
1. In den **Einstellungen** die Übergabe auf **Copilot Chat** umstellen.
2. GHE-Adresse eintragen.
3. Workflow erneut starten – PAGER kopiert den Prompt und öffnet Copilot Chat.
"""
