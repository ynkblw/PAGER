"""Einstiegspunkt: ``python -m pager`` bzw. ``pager``."""

from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from pager import APP_NAME, __version__
from pager.config import Settings
from pager.ui import theme
from pager.ui.main_window import MainWindow
from pager.ui.widgets.common import ShrinkableCombos, WheelScrollsPage


def main() -> int:
    if "--lessons-mcp" in sys.argv[1:]:  # MCP-Server der Lessons-Bibliothek (siehe pager.lessons)
        from pager.lessons.mcp_server import main as lessons_mcp

        return lessons_mcp()
    if sys.platform == "win32":
        # Eigenes Taskleisten-Icon statt python.exe
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(f"pager.app.{__version__}")

    if getattr(sys, "frozen", False):
        # Als .app/.exe gestartet: PATH für node/npx/claude/copilot vervollständigen
        from pager.agent.profiles import extend_search_path

        extend_search_path()

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(__version__)
    app.setWindowIcon(theme.app_icon())
    theme.apply(app)
    wheel_guard = WheelScrollsPage(app)
    app.installEventFilter(wheel_guard)
    combos = ShrinkableCombos(app)  # responsives Layout: lange Auswahllisten dürfen schmaler werden
    app.installEventFilter(combos)

    window = MainWindow(Settings.load())
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
