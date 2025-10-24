from __future__ import annotations

from PyQt6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLabel,
    QLineEdit,
    QVBoxLayout,
    QHBoxLayout,
    QPushButton,
    QCheckBox,
    QFrame,
)
from PyQt6.QtCore import Qt

from core import users
from core.auth import biometrics_available, verify_biometrics
from core.quick_login import load_quick_login, save_quick_login, clear_quick_login


class LoginDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Iniciar sesión")
        self.setModal(True)
        self.user: dict | None = None
        self._quick_data = load_quick_login() if biometrics_available() else None
        self._quick_panel: QFrame | None = None

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(12)

        if self._quick_data:
            self._quick_panel = self._build_quick_panel()
            root.addWidget(self._quick_panel)

        form = QFormLayout()
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        root.addLayout(form)

        self.edit_employee = QLineEdit()
        self.edit_employee.setPlaceholderText("ID de empleado (8 caracteres)")
        self.edit_employee.setMaxLength(8)
        form.addRow("ID de empleado:", self.edit_employee)

        self.edit_password = QLineEdit()
        self.edit_password.setEchoMode(QLineEdit.EchoMode.Password)
        self.edit_password.setPlaceholderText("Contraseña")
        form.addRow("Contraseña:", self.edit_password)

        self.lbl_error = QLabel("")
        self.lbl_error.setStyleSheet("color:#c00;")
        self.lbl_error.setAlignment(Qt.AlignmentFlag.AlignCenter)
        form.addRow(self.lbl_error)

        self.chk_remember = QCheckBox("Recordar y permitir inicio con biometría en este equipo")
        self.chk_remember.setVisible(biometrics_available())
        self.chk_remember.setChecked(self._quick_data is None and biometrics_available())
        root.addWidget(self.chk_remember)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

    def _build_quick_panel(self) -> QFrame:
        frame = QFrame()
        frame.setStyleSheet(
            "QFrame {border:1px solid #d0d5dd; border-radius:8px; background:#f8fafc; padding:8px;}"
        )
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(6)

        title = QLabel("Acceso rápido con biometría")
        title.setStyleSheet("font-weight:bold;")
        layout.addWidget(title)

        detail = QLabel(f"{self._quick_data.get('name') or 'Usuario guardado'} ({self._quick_data['employee_id']})")
        detail.setWordWrap(True)
        layout.addWidget(detail)

        buttons_row = QHBoxLayout()
        buttons_row.addStretch(1)
        btn_use = QPushButton("Usar biometría")
        btn_use.clicked.connect(self._attempt_biometric_login)
        buttons_row.addWidget(btn_use)

        btn_forget = QPushButton("Olvidar acceso")
        btn_forget.clicked.connect(self._forget_quick_login)
        buttons_row.addWidget(btn_forget)
        layout.addLayout(buttons_row)
        return frame

    def _attempt_biometric_login(self) -> None:
        if not self._quick_data:
            return
        ok = verify_biometrics("Iniciar sesión con biometría")
        if not ok:
            self.lbl_error.setText("No se pudo validar la autenticación biométrica.")
            return
        user = users.get_user_by_employee(self._quick_data["employee_id"])
        if not user:
            self.lbl_error.setText("El usuario guardado ya no existe.")
            self._forget_quick_login()
            return
        if user.get("must_change_password"):
            self.lbl_error.setText("Actualiza la contraseña antes de usar biometría.")
            return
        self.user = user
        self.accept()

    def _forget_quick_login(self) -> None:
        clear_quick_login()
        self._quick_data = None
        if self._quick_panel:
            self._quick_panel.hide()
        self.lbl_error.setText("Acceso rápido eliminado.")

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
        if biometrics_available() and self.chk_remember.isVisible():
            if self.chk_remember.isChecked():
                save_quick_login(user["employee_id"], user["name"])
            elif self._quick_data and self._quick_data.get("employee_id") == user["employee_id"]:
                clear_quick_login()
        self.accept()
