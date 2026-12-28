"""Точка входа в PROJECT A — MVP 0.1."""

from __future__ import annotations

import os
import sys

# Позволяет запускать как `python kompanion/main.py` и `python -m kompanion.main`.
_here = os.path.dirname(os.path.abspath(__file__))
if _here not in sys.path:
    sys.path.insert(0, _here)

from PySide6.QtWidgets import QApplication

from core.app import AppController
from gui.main_window import MainWindow


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("PROJECT A")
    app.setApplicationVersion("0.1.0")

    controller = AppController(config_path="config.json", db_path="data/kompanion.db")
    window = MainWindow(controller)
    window.show()

    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
