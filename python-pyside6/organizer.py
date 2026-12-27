# -*- coding: utf-8 -*-
"""Downloads Organizer v2 - Entry point (GUI, --background tray, or --silent one-shot)."""

from __future__ import annotations

import sys

from core.config import APP_NAME, APP_VERSION, ConfigManager
from core.engine import execute_organize


def main() -> None:
    config = ConfigManager()

    # Headless one-shot organize (no Qt GUI overhead)
    if "--silent" in sys.argv:
        try:
            execute_organize(config.snapshot(), None, trigger="silent")
        except Exception:
            pass
        sys.exit(0)

    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication
    from ui.main_window import MainWindow

    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(APP_VERSION)
    app.setQuitOnLastWindowClosed(False)

    start_hidden = "--background" in sys.argv
    window = MainWindow(config, start_hidden=start_hidden)
    if not start_hidden:
        window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
