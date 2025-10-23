from __future__ import annotations

from typing import Dict, Any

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
    QCheckBox,
    QMessageBox,
    QFrame,
)
from PyQt6.QtCore import Qt

from core import users

PERMISSION_KEYS = [
    ("can_dashboard", "Dashboard"),
    ("can_cotizador", "Cotizador"),
    ("can_sales", "Ventas"),
    ("can_calendar", "Calendario"),
    ("can_clients", "Clientes"),
    ("can_haf", "HaF"),
    ("can_inventory", "Inventario"),
    ("can_prices", "Precios"),
    ("can_company", "Empresa"),
]


class RolesPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._roles: list[dict[str, Any]] = []
        self._current_role_id: int | None = None
        self._build_ui()
        self.reload_roles()

    def _build_ui(self) -> None:
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(16)

        self.list_roles = QListWidget()
        self.list_roles.itemSelectionChanged.connect(self._on_selection_changed)
        layout.addWidget(self.list_roles, 1)

        right = QFrame()
        right.setStyleSheet("background:#fafafa;border:1px solid #e0e0e0;border-radius:8px;")
        form = QFormLayout(right)
        form.setContentsMargins(12, 12, 12, 12)
        form.setSpacing(6)

        self.edit_name = QLineEdit()
        form.addRow("Nombre del rol", self.edit_name)

        self.checkbox_read_only = QCheckBox("Solo lectura (auditor)")
        form.addRow(self.checkbox_read_only)

        self.permission_checkboxes = {}
        for key, label in PERMISSION_KEYS:
            cb = QCheckBox(label)
            self.permission_checkboxes[key] = cb
            form.addRow(cb)

        buttons_layout = QHBoxLayout()
        self.btn_save = QPushButton("Guardar")
        self.btn_save.clicked.connect(self._save_role)
        buttons_layout.addWidget(self.btn_save)

        self.btn_new = QPushButton("Rol nuevo")
        self.btn_new.clicked.connect(self._new_role)
        buttons_layout.addWidget(self.btn_new)

        self.btn_delete = QPushButton("Eliminar")
        self.btn_delete.clicked.connect(self._delete_role)
        buttons_layout.addWidget(self.btn_delete)

        form.addRow(buttons_layout)

        layout.addWidget(right, 1)

    def reload_roles(self) -> None:
        self._roles = users.list_roles()
        self.list_roles.blockSignals(True)
        self.list_roles.clear()
        for role in self._roles:
            item = QListWidgetItem(f"{role['name']}")
            item.setData(Qt.ItemDataRole.UserRole, role)
            self.list_roles.addItem(item)
        self.list_roles.blockSignals(False)
        self._current_role_id = None
        self.list_roles.setCurrentRow(0)

    def _on_selection_changed(self) -> None:
        item = self.list_roles.currentItem()
        role = item.data(Qt.ItemDataRole.UserRole) if item else None
        if not role:
            self._current_role_id = None
            self.edit_name.clear()
            self.checkbox_read_only.setChecked(False)
            for cb in self.permission_checkboxes.values():
                cb.setChecked(False)
            return
        self._current_role_id = role["id"]
        self.edit_name.setText(role["name"])
        self.checkbox_read_only.setChecked(role.get("read_only", False))
        permissions = role.get("permissions", {})
        for key, cb in self.permission_checkboxes.items():
            cb.setChecked(bool(permissions.get(key)))
        if role["name"] == "Admin":
            self.edit_name.setEnabled(False)
            self.btn_delete.setEnabled(False)
            self.checkbox_read_only.setEnabled(False)
        else:
            self.edit_name.setEnabled(True)
            self.btn_delete.setEnabled(True)
            self.checkbox_read_only.setEnabled(True)

    def _collect_permissions(self) -> dict[str, bool]:
        return {key: cb.isChecked() for key, cb in self.permission_checkboxes.items()}

    def _save_role(self) -> None:
        name = self.edit_name.text()
        permissions = self._collect_permissions()
        try:
            if self._current_role_id is None:
                users.create_role(name, permissions, read_only=self.checkbox_read_only.isChecked())
            else:
                users.update_role(
                    self._current_role_id,
                    name,
                    permissions,
                    read_only=self.checkbox_read_only.isChecked(),
                )
        except ValueError as err:
            QMessageBox.warning(self, "Error", str(err))
            return
        self.reload_roles()

    def _new_role(self) -> None:
        self._current_role_id = None
        self.edit_name.clear()
        self.checkbox_read_only.setChecked(False)
        for cb in self.permission_checkboxes.values():
            cb.setChecked(False)
        self.edit_name.setEnabled(True)
        self.checkbox_read_only.setEnabled(True)
        self.btn_delete.setEnabled(False)

    def _delete_role(self) -> None:
        if self._current_role_id is None:
            return
        reply = QMessageBox.question(
            self,
            "Eliminar rol",
            "¿Seguro que deseas eliminar este rol?",
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        try:
            users.delete_role(self._current_role_id)
        except ValueError as err:
            QMessageBox.warning(self, "Error", str(err))
            return
        self.reload_roles()
