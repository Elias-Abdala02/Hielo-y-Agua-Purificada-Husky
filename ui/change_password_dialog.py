from __future__ import annotations

from PyQt6.QtWidgets import QDialog, QDialogButtonBox, QFormLayout, QLabel, QLineEdit
from PyQt6.QtCore import Qt

from core.security import validate_password_strength


class ChangePasswordDialog(QDialog):
    def __init__(self, parent=None, force: bool = True):
        super().__init__(parent)
        self.setWindowTitle("Cambiar contraseña")
        self.setModal(True)
        layout = QFormLayout(self)

        self.edit_new = QLineEdit()
        self.edit_new.setEchoMode(QLineEdit.EchoMode.Password)
        layout.addRow("Nueva contraseña:", self.edit_new)

        self.edit_confirm = QLineEdit()
        self.edit_confirm.setEchoMode(QLineEdit.EchoMode.Password)
        layout.addRow("Confirmar contraseña:", self.edit_confirm)

        self.lbl_error = QLabel("")
        self.lbl_error.setStyleSheet("color:#c00;")
        self.lbl_error.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addRow(self.lbl_error)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok |
            (QDialogButtonBox.StandardButton.Cancel if not force else QDialogButtonBox.StandardButton.NoButton)
        )
        buttons.accepted.connect(self._on_accept)
        if not force:
            buttons.rejected.connect(self.reject)
        layout.addRow(buttons)

        self.password: str | None = None

    def _on_accept(self) -> None:
        pwd = self.edit_new.text()
        confirm = self.edit_confirm.text()
        if pwd != confirm:
            self.lbl_error.setText("Las contraseñas no coinciden.")
            return
        ok, message = validate_password_strength(pwd)
        if not ok:
            self.lbl_error.setText(message)
            return
        self.password = pwd
        self.accept()
