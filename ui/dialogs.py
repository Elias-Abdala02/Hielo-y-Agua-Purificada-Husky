from PyQt6.QtWidgets import QDialog, QDialogButtonBox, QFormLayout
from PyQt6.QtWidgets import QLineEdit as QLE, QLabel

from core.auth import pin_hint, verify_pin, verify_biometrics

class LockDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Autorización requerida")
        self.setModal(True)
        layout = QFormLayout(self)

        self.pin = QLE()
        self.pin.setEchoMode(QLE.EchoMode.Password)
        self.pin.setPlaceholderText("Introduce el PIN")
        layout.addRow("PIN:", self.pin)

        layout.addRow("", QLabel(f"<small style='color:#666'>{pin_hint()}</small>"))

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Cancel | QDialogButtonBox.StandardButton.Ok
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)

    def value(self) -> str:
        return self.pin.text().strip()
