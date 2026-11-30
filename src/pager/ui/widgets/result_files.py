"""Ergebnis als Dateien: listet, was der Agent im Arbeitsordner angelegt hat, zum Öffnen und Speichern."""

from __future__ import annotations

import datetime as dt
import shutil
from pathlib import Path

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QFileDialog, QFrame, QHBoxLayout, QMessageBox, QScrollArea, QVBoxLayout, QWidget,
)

from pager.core.workspace import RunWorkspace
from pager.ui.widgets.common import button, clear_layout, label

ICONS = {
    ".md": "📝", ".txt": "📝", ".pdf": "📕", ".docx": "📘", ".doc": "📘", ".xlsx": "📗", ".xls": "📗",
    ".csv": "📗", ".pptx": "📙", ".png": "🖼", ".jpg": "🖼", ".jpeg": "🖼", ".svg": "🖼", ".zip": "🗜",
    ".json": "🧾", ".yaml": "🧾", ".yml": "🧾", ".xml": "🧾", ".html": "🌐", ".py": "🧩", ".scl": "🧩",
}


def _size(n: int) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}".replace(".", ",")
        n /= 1024
    return ""


class ResultFilesPanel(QWidget):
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

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        host = QWidget()
        self.rows = QVBoxLayout(host)
        self.rows.setContentsMargins(0, 0, 0, 0)
        self.rows.setSpacing(8)
        scroll.setWidget(host)
        lay.addWidget(scroll, 1)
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
            self._rebuild(files)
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
        return n

    def _rebuild(self, files: list[Path]) -> None:
        clear_layout(self.rows)
        for path in files:
            self.rows.addWidget(self._row(path))
        self.rows.addStretch()

    def _row(self, path: Path) -> QWidget:
        row = QFrame()
        row.setObjectName("ResultFileRow")
        lay = QHBoxLayout(row)
        lay.setContentsMargins(12, 8, 8, 8)
        lay.setSpacing(10)
        lay.addWidget(label(ICONS.get(path.suffix.lower(), "📄"), "H3"))
        texts = QVBoxLayout()
        texts.setSpacing(0)
        name = label(path.name)
        name.setStyleSheet("font-weight: 600;")
        texts.addWidget(name)
        rel = path.relative_to(self.ws.root)
        st = path.stat()
        where = f"{rel.parent.as_posix()}  ·  " if rel.parent != Path(".") else ""
        changed = dt.datetime.fromtimestamp(st.st_mtime).strftime("%d.%m.%Y %H:%M")
        texts.addWidget(label(f"{where}{_size(st.st_size)}  ·  {changed}", "Faint"))
        lay.addLayout(texts, 1)
        open_btn = button("Öffnen", "ghost")
        open_btn.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(path))))
        save_btn = button("Speichern unter …")
        save_btn.clicked.connect(lambda: self.save_one(path))
        lay.addWidget(open_btn)
        lay.addWidget(save_btn)
        return row

    # ---- Speichern -----------------------------------------------------
    def save_one(self, path: Path) -> None:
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
