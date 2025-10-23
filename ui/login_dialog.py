from __future__ import annotations

from PyQt6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLabel,
    QLineEdit,
)
from PyQt6.QtCore import Qt

from core import users


class LoginDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Iniciar sesión")
        self.setModal(True)
        layout = QFormLayout(self)

        self.edit_employee = QLineEdit()
        self.edit_employee.setPlaceholderText("ID de empleado (8 caracteres)")
        self.edit_employee.setMaxLength(8)
        layout.addRow("ID de empleado:", self.edit_employee)

        self.edit_password = QLineEdit()
        self.edit_password.setEchoMode(QLineEdit.EchoMode.Password)
        self.edit_password.setPlaceholderText("Contraseña")
        layout.addRow("Contraseña:", self.edit_password)

        self.lbl_error = QLabel("")
        self.lbl_error.setStyleSheet("color:#c00;")
        self.lbl_error.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addRow(self.lbl_error)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)

        self.user: dict | None = None

    def _on_accept(self) -> None:
        emp = self.edit_employee.text().strip().upper()
        pwd = self.edit_password.text()
        if not emp or not pwd:
            self.lbl_error.setText("Ingresa ID y contraseña.")
            return
        user = users.authenticate(emp, pwd)
        if not user:
            self.lbl_error.setText("Credenciales inválidas.")
            return
        self.user = user
        self.accept()
