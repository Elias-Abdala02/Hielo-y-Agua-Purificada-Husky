# main.py
import sys
from PyQt6.QtWidgets import QApplication
from ui.window import Cotizador

if __name__ == "__main__":
    app = QApplication(sys.argv)
    w = Cotizador()
    w.show()
    sys.exit(app.exec())
