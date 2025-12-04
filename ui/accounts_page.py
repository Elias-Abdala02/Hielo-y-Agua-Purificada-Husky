from __future__ import annotations

from typing import Dict, Any

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QWidget,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QHBoxLayout,
    QListWidget,
    QListWidgetItem,
    QFormLayout,
    QLineEdit,
    QComboBox,
    QMessageBox,
)

from core import users
from core.security import validate_password_strength


class AccountsPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._users: list[Dict[str, Any]] = []
        self._roles: list[Dict[str, Any]] = []
        self._current_user_id: int | None = None
        self._build_ui()
        self.reload_data(select_user_id=self._current_user_id)

    def _build_ui(self) -> None:
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(16)

        self.list_users = QListWidget()
        self.list_users.itemSelectionChanged.connect(self._on_selection_changed)
        layout.addWidget(self.list_users, 1)

        form_widget = QWidget()
        form = QFormLayout(form_widget)
        form.setContentsMargins(12, 12, 12, 12)
        form.setSpacing(6)

        self.edit_name = QLineEdit()
        form.addRow("Nombre", self.edit_name)

        self.edit_employee = QLineEdit()
        self.edit_employee.setPlaceholderText("Se generará automáticamente al crear la cuenta")
        self.edit_employee.setReadOnly(True)
        form.addRow("ID empleado", self.edit_employee)

        self.combo_role = QComboBox()
        form.addRow("Rol", self.combo_role)

        self.edit_password = QLineEdit()
        self.edit_password.setEchoMode(QLineEdit.EchoMode.Password)
        form.addRow("Contraseña", self.edit_password)

        buttons_layout = QHBoxLayout()
        self.btn_save = QPushButton("Guardar")
        self.btn_save.clicked.connect(self._save_user)
        buttons_layout.addWidget(self.btn_save)

        self.btn_new = QPushButton("Cuenta nueva")
        self.btn_new.clicked.connect(self._new_user)
        buttons_layout.addWidget(self.btn_new)

        self.btn_reset_password = QPushButton("Reset contraseña")
        self.btn_reset_password.clicked.connect(self._reset_password)
        buttons_layout.addWidget(self.btn_reset_password)

        form.addRow(buttons_layout)

        layout.addWidget(form_widget, 1)

    def reload_data(self, *, select_user_id: int | None = None, select_employee_id: str | None = None) -> None:
        self._users = users.list_users()
        self._roles = users.list_roles()
        self.combo_role.clear()
        for role in self._roles:
            self.combo_role.addItem(role["name"], role["id"])
        self.list_users.blockSignals(True)
        self.list_users.clear()
        selected_item = None
        for user in self._users:
            item = QListWidgetItem(f"{user['employee_id']} – {user['name']}")
            item.setData(Qt.ItemDataRole.UserRole, user)
            self.list_users.addItem(item)
            if select_user_id is not None and user["id"] == select_user_id:
                selected_item = item
            elif select_employee_id is not None and user["employee_id"] == select_employee_id:
                selected_item = item
        self.list_users.blockSignals(False)
        self._current_user_id = None
        if selected_item is not None:
            row = self.list_users.row(selected_item)
            self.list_users.setCurrentRow(row)
        elif self.list_users.count() > 0:
            self.list_users.setCurrentRow(0)
        else:
            self._on_selection_changed()

    def _on_selection_changed(self) -> None:
        item = self.list_users.currentItem()
        user = item.data(Qt.ItemDataRole.UserRole) if item else None
        if not user:
            self._current_user_id = None
            self.edit_name.clear()
            self.edit_employee.clear()
            self.edit_employee.setPlaceholderText("Se generará automáticamente al crear la cuenta")
            self.combo_role.setCurrentIndex(-1)
            self.edit_password.clear()
            self.btn_reset_password.setEnabled(False)
            return
        self._current_user_id = user["id"]
        self.edit_name.setText(user.get("name", ""))
        self.edit_employee.setText(user.get("employee_id", ""))
        self.edit_password.clear()
        role = user.get("role")
        if role:
            index = self.combo_role.findData(role.get("id"))
            if index != -1:
                self.combo_role.setCurrentIndex(index)
        self.btn_reset_password.setEnabled(True)

    def _collect_role_id(self) -> int:
        role_id = self.combo_role.currentData()
        if role_id is None:
            raise ValueError("Selecciona un rol")
        return role_id

    def _save_user(self) -> None:
        name = self.edit_name.text().strip()
        if not name:
            QMessageBox.warning(self, "Error", "El nombre es obligatorio")
            return
        try:
            role_id = self._collect_role_id()
        except ValueError as err:
            QMessageBox.warning(self, "Error", str(err))
            return

        if self._current_user_id is None:
            password = self.edit_password.text()
            if not password:
                QMessageBox.warning(self, "Error", "La contraseña es obligatoria.")
                return
            try:
                user = users.create_user(name, password, role_id, employee_id=None, must_change=True)
            except ValueError as err:
                QMessageBox.warning(self, "Error", str(err))
                return
            QMessageBox.information(
                self,
                "Cuenta creada",
                f"Se creó la cuenta para {user['name']}.\nID asignado: {user['employee_id']}",
            )
            self.edit_password.clear()
            self.reload_data(select_employee_id=user["employee_id"])
        else:
            self.btn_reset_password.setEnabled(True)
            users.assign_role(self._current_user_id, role_id)
            QMessageBox.information(self, "Rol asignado", "Se actualizó el rol del usuario")
            self.reload_data(select_user_id=self._current_user_id)

    def _new_user(self) -> None:
        self._current_user_id = None
        self.edit_name.clear()
        self.edit_employee.clear()
        self.edit_employee.setPlaceholderText("Se generará automáticamente al crear la cuenta")
        self.edit_password.clear()
        self.combo_role.setCurrentIndex(0 if self.combo_role.count() > 0 else -1)
        self.btn_reset_password.setEnabled(False)

    def _reset_password(self) -> None:
        if self._current_user_id is None:
            return
        password, ok = QLineEdit.getText(self, "Nueva contraseña", "Introduce la nueva contraseña:")
        if not ok or not password:
            return
        ok, message = validate_password_strength(password)
        if not ok:
            QMessageBox.warning(self, "Error", message)
            return
        try:
            users.reset_password(self._current_user_id, password)
            QMessageBox.information(self, "Contraseña actualizada", "El usuario deberá cambiarla al iniciar sesión")
        except ValueError as err:
            QMessageBox.warning(self, "Error", str(err))

        self.reload_data()
