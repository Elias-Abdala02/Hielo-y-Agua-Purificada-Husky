import sys

from PyQt6.QtWidgets import QApplication, QMessageBox

from core.bootstrap import DatabaseInitializationError, ensure_schema
from ui.window import Cotizador

if __name__ == "__main__":
    app = QApplication(sys.argv)
    try:
        ensure_schema()
    except DatabaseInitializationError as exc:
        QMessageBox.critical(None, "Error de base de datos", str(exc))
        sys.exit(1)
    except Exception as exc:  # pragma: no cover - protección adicional
        QMessageBox.critical(None, "Error de inicialización", str(exc))
        sys.exit(1)

    window = Cotizador()
    window.show()
    sys.exit(app.exec())
