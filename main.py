# main.py
import sys

from PyQt6.QtWidgets import QApplication

from core.bootstrap import ensure_schema
from ui.window import Cotizador

if __name__ == "__main__":
    ensure_schema()
    app = QApplication(sys.argv)
    w = Cotizador()
    w.show()
    sys.exit(app.exec())
