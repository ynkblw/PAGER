"""Ergebnis als Dateien: zeigt, was der Agent im Arbeitsordner angelegt hat, zum Öffnen und Speichern."""

from __future__ import annotations

import datetime as dt
import shutil
from pathlib import Path

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QFileDialog, QHBoxLayout, QMessageBox, QVBoxLayout, QWidget

from pager.core.workspace import OUTPUT_DIR, RunWorkspace
from pager.ui.widgets.common import button, label
from pager.ui.widgets.coverflow import CoverFlow


def _size(n: int) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}".replace(".", ",")
        n /= 1024
    return ""


class ResultFilesPanel(QWidget):
    """Ergebnis-Dateien im Coverflow: mittlere Datei öffnen oder speichern, alle auf einmal speichern."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.ws: RunWorkspace | None = None
        self._shown: list[tuple[str, float, int]] = []
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(10)

        head = QHBoxLayout()
        titles = QVBoxLayout()
        titles.setSpacing(2)
        titles.addWidget(label("📁  Ergebnis-Dateien", "H3"))
        self.sub = label("", "Faint", wrap=True)
        titles.addWidget(self.sub)
        head.addLayout(titles, 1)
        self.save_all_btn = button("Alle speichern …", "primary")
        self.save_all_btn.clicked.connect(self.save_all)
        head.addWidget(self.save_all_btn, 0, Qt.AlignTop)
        lay.addLayout(head)

        self.flow = CoverFlow()
        self.flow.current_changed.connect(self._show_current)
        self.flow.activated.connect(lambda i: self.open_file(self.flow.paths[i]))
        lay.addWidget(self.flow, 1)

        self.details = QWidget()
        dl = QVBoxLayout(self.details)
        dl.setContentsMargins(0, 0, 0, 0)
        dl.setSpacing(2)
        self.name = label("", "H3")
        self.name.setAlignment(Qt.AlignCenter)
        self.info = label("", "Faint")
        self.info.setAlignment(Qt.AlignCenter)
        dl.addWidget(self.name)
        dl.addWidget(self.info)
        row = QHBoxLayout()
        row.setSpacing(8)
        row.addStretch()
        self.prev_btn = button("←", "ghost", "Vorherige Datei (Pfeiltaste links)")
        self.prev_btn.clicked.connect(lambda: self.flow.go(self.flow.current() - 1))
        self.open_btn = button("Öffnen")
        self.open_btn.clicked.connect(lambda: self.open_file(self.flow.current_path()))
        self.save_btn = button("Speichern unter …")
        self.save_btn.clicked.connect(lambda: self.save_one(self.flow.current_path()))
        self.next_btn = button("→", "ghost", "Nächste Datei (Pfeiltaste rechts)")
        self.next_btn.clicked.connect(lambda: self.flow.go(self.flow.current() + 1))
        for b in (self.prev_btn, self.open_btn, self.save_btn, self.next_btn):
            row.addWidget(b)
        row.addStretch()
        dl.addSpacing(8)
        dl.addLayout(row)
        lay.addWidget(self.details)

        self.empty = label("", "Muted", wrap=True)
        self.empty.setAlignment(Qt.AlignCenter)
        lay.addWidget(self.empty)

    # ------------------------------------------------------------------
    def set_workspace(self, ws: RunWorkspace | None) -> None:
        self.ws = ws
        self._shown = []
        self.refresh(running=False)

    def files(self) -> list[Path]:
        return self.ws.result_files() if self.ws else []

    def refresh(self, running: bool) -> int:
        files = self.files()
        state = []
        for f in files:
            try:
                st = f.stat()
            except OSError:
                continue
            state.append((str(f), st.st_mtime, st.st_size))
        if state != self._shown:
            self._shown = state
            self.flow.set_files(files)
        n = len(files)
        self.save_all_btn.setEnabled(n > 0 and not running)
        if n:
            self.sub.setText(f"{n} Datei{'en' if n != 1 else ''} vom Agenten angelegt"
                             + (" – der Agent arbeitet noch …" if running else ""))
        else:
            self.sub.setText("")
        self.empty.setText("⏳  Noch keine Dateien – der Agent arbeitet …" if running
                           else "Der Agent hat keine Dateien im Arbeitsordner abgelegt.")
        self.empty.setVisible(n == 0)
        self.flow.setVisible(n > 0)
        self.details.setVisible(n > 0)
        self._show_current(self.flow.current())
        return n

    def _show_current(self, index: int) -> None:
        paths = self.flow.paths
        if not (0 <= index < len(paths)) or not self.ws:
            return
        path = paths[index]
        self.name.setText(path.name)
        try:
            st = path.stat()
            rel = path.relative_to(self.ws.root)
            where = f"{rel.parent.as_posix()}  ·  " if rel.parent not in (Path("."), Path(OUTPUT_DIR)) else ""
            changed = dt.datetime.fromtimestamp(st.st_mtime).strftime("%d.%m.%Y %H:%M")
            count = f"  ·  {index + 1} von {len(paths)}" if len(paths) > 1 else ""
            self.info.setText(f"{where}{_size(st.st_size)}  ·  {changed}{count}")
        except (OSError, ValueError):
            self.info.setText("")
        many = len(paths) > 1
        self.prev_btn.setVisible(many)
        self.next_btn.setVisible(many)
        self.prev_btn.setEnabled(index > 0)
        self.next_btn.setEnabled(index < len(paths) - 1)

    @staticmethod
    def open_file(path: Path | None) -> None:
        if path:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))

    # ---- Speichern -----------------------------------------------------
    def save_one(self, path: Path | None) -> None:
        if not path:
            return
        suffix = path.suffix.lower()
        flt = f"{suffix[1:].upper()} (*{suffix});;Alle Dateien (*)" if suffix else "Alle Dateien (*)"
        target, _ = QFileDialog.getSaveFileName(self, "Datei speichern", str(Path.home() / path.name), flt)
        if not target:
            return
        try:
            shutil.copy2(path, target)
        except OSError as exc:
            QMessageBox.warning(self, "Speichern fehlgeschlagen", str(exc))

    def save_all(self) -> None:
        files = self.files()
        if not files or not self.ws:
            return
        folder = QFileDialog.getExistingDirectory(self, "Ordner für die Ergebnis-Dateien wählen", str(Path.home()))
        if not folder:
            return
        rels = [f.relative_to(self.ws.root) for f in files]
        existing = [r for r in rels if (Path(folder) / r).exists()]
        if existing and QMessageBox.question(
                self, "Dateien überschreiben?",
                f"{len(existing)} Datei(en) gibt es dort schon, z. B. {existing[0].as_posix()}.\nÜberschreiben?") \
                != QMessageBox.Yes:
            return
        try:
            for src, rel in zip(files, rels):
                dest = Path(folder) / rel
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dest)
        except OSError as exc:
            QMessageBox.warning(self, "Speichern fehlgeschlagen", str(exc))
            return
        QMessageBox.information(self, "Gespeichert", f"{len(files)} Datei(en) gespeichert in:\n{folder}")
