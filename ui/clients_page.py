from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List

from PyQt6.QtWidgets import (
    QWidget,
    QLabel,
    QLineEdit,
    QTextEdit,
    QComboBox,
    QCheckBox,
    QDoubleSpinBox,
    QFormLayout,
    QVBoxLayout,
    QHBoxLayout,
    QPushButton,
    QListWidget,
    QListWidgetItem,
    QGroupBox,
)
from PyQt6.QtCore import Qt, pyqtSignal

from core.records import add_client, get_clients
from core.favor import get_client_balance, clear_client


CLIENT_TYPES = [
    "Persona",
    "Banquetera",
    "Tienda",
    "Restaurante",
    "Distribuidor",
    "Otro",
]

CONTACT_METHODS = ["WhatsApp", "Llamada", "Otro"]


class ClientsPage(QWidget):
    client_saved = pyqtSignal(dict)
    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.current_client_id: str | None = None
        self.current_client: Dict[str, Any] | None = None
        self._build_ui()
        self._load_clients()

    # ------------------------------------------------------------------ UI
    def _build_ui(self) -> None:
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(16)

        form_panel = QWidget()
        form_layout = QVBoxLayout(form_panel)
        form_layout.setContentsMargins(0, 0, 0, 0)
        form_layout.setSpacing(10)

        form_layout.addWidget(self._build_general_box())
        form_layout.addWidget(self._build_location_box())
        form_layout.addWidget(self._build_contact_box())
        form_layout.addWidget(self._build_operational_box())
        form_layout.addWidget(self._build_sales_box())

        buttons = QHBoxLayout()
        self.btn_new = QPushButton("Nuevo")
        self.btn_new.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_new.clicked.connect(self._reset_form)
        buttons.addWidget(self.btn_new)

        self.btn_save = QPushButton("Guardar")
        self.btn_save.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_save.clicked.connect(self._save_client)
        buttons.addWidget(self.btn_save)
        buttons.addStretch(1)

        form_layout.addLayout(buttons)

        self.lbl_status = QLabel("")
        form_layout.addWidget(self.lbl_status)

        root.addWidget(form_panel, 1)

        # Historial de clientes
        history_panel = QWidget()
        history_layout = QVBoxLayout(history_panel)
        history_layout.setContentsMargins(0, 0, 0, 0)
        history_layout.setSpacing(6)

        lbl_list = QLabel("Clientes registrados")
        lbl_list.setStyleSheet("color:#444;font-weight:bold;")
        history_layout.addWidget(lbl_list)

        self.list_clients = QListWidget()
        self.list_clients.setSelectionMode(QListWidget.SelectionMode.SingleSelection)
        self.list_clients.setAlternatingRowColors(True)
        self.list_clients.setMinimumWidth(260)
        self.list_clients.itemClicked.connect(self._on_client_selected)
        history_layout.addWidget(self.list_clients, 1)

        root.addWidget(history_panel, 0)

    def _build_general_box(self) -> QWidget:
        box = QGroupBox("Datos generales")
        form = QFormLayout(box)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)

        self.nombre = QLineEdit()
        self.nombre.setPlaceholderText("Nombre del cliente")
        form.addRow("Nombre", self.nombre)

        self.razon_social = QLineEdit()
        self.razon_social.setPlaceholderText("Razón social")
        form.addRow("Razón social", self.razon_social)

        self.alias = QLineEdit()
        self.alias.setPlaceholderText("Alias o nombre comercial")
        form.addRow("Alias", self.alias)

        tipo_row = QHBoxLayout()
        self.tipo = QComboBox()
        self.tipo.addItems(CLIENT_TYPES)
        self.tipo.currentTextChanged.connect(self._update_tipo_otro)
        tipo_row.addWidget(self.tipo)
        self.tipo_otro = QLineEdit()
        self.tipo_otro.setPlaceholderText("Especifica tipo de cliente")
        self.tipo_otro.setVisible(False)
        tipo_row.addWidget(self.tipo_otro)
        form.addRow("Tipo de cliente", tipo_row)

        return box

    def _build_location_box(self) -> QWidget:
        box = QGroupBox("Ubicación")
        form = QFormLayout(box)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)

        self.direccion = QTextEdit()
        self.direccion.setPlaceholderText("Dirección completa")
        self.direccion.setMaximumHeight(60)
        form.addRow("Dirección", self.direccion)

        self.colonia = QLineEdit()
        self.colonia.setPlaceholderText("Colonia o zona de reparto")
        form.addRow("Colonia/Zona", self.colonia)

        self.link = QLineEdit()
        self.link.setPlaceholderText("Link de Google Maps")
        form.addRow("Link", self.link)

        self.indicaciones = QTextEdit()
        self.indicaciones.setPlaceholderText("Indicaciones adicionales")
        self.indicaciones.setMaximumHeight(60)
        form.addRow("Indicaciones", self.indicaciones)

        return box

    def _build_contact_box(self) -> QWidget:
        box = QGroupBox("Contacto")
        form = QFormLayout(box)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)

        self.telefono = QLineEdit()
        self.telefono.setPlaceholderText("Número principal")
        form.addRow("Teléfono", self.telefono)

        self.telefono_sec = QLineEdit()
        self.telefono_sec.setPlaceholderText("Número secundario")
        form.addRow("Teléfono 2", self.telefono_sec)

        self.contacto = QLineEdit()
        self.contacto.setPlaceholderText("Nombre de contacto")
        form.addRow("Contacto", self.contacto)

        self.medio = QComboBox()
        self.medio.addItems(CONTACT_METHODS)
        form.addRow("Medio preferido", self.medio)

        return box

    def _build_operational_box(self) -> QWidget:
        box = QGroupBox("Información operativa")
        form = QFormLayout(box)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)

        self.tiene_nevera = QCheckBox("El cliente tiene nevera")
        self.tiene_nevera.toggled.connect(self._toggle_capacidad)
        form.addRow(self.tiene_nevera)

        self.capacidad_nevera = QLineEdit()
        self.capacidad_nevera.setPlaceholderText("Capacidad (kg o bolsas)")
        self.capacidad_nevera.setEnabled(False)
        form.addRow("Capacidad", self.capacidad_nevera)

        self.permitido_favor = QCheckBox("Permitir hielo a favor")
        form.addRow(self.permitido_favor)

        return box

    def _build_sales_box(self) -> QWidget:
        box = QGroupBox("Condiciones de venta")
        form = QFormLayout(box)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)

        self.precio_factor = QDoubleSpinBox()
        self.precio_factor.setRange(0.0, 100.0)
        self.precio_factor.setDecimals(3)
        self.precio_factor.setSingleStep(0.05)
        self.precio_factor.setValue(1.0)
        form.addRow("Multiplicador de precio", self.precio_factor)

        return box

    # ----------------------------------------------------------------- state helpers
    def _update_tipo_otro(self, value: str) -> None:
        self.tipo_otro.setVisible(value == "Otro")
        if value != "Otro":
            self.tipo_otro.clear()

    def _toggle_capacidad(self, checked: bool) -> None:
        self.capacidad_nevera.setEnabled(checked)
        if not checked:
            self.capacidad_nevera.clear()

    def _set_status(self, message: str, success: bool = True) -> None:
        color = "#0a7" if success else "#c00"
        self.lbl_status.setText(f"<small style='color:{color}'>{message}</small>")

    # ----------------------------------------------------------------- persistence
    def _collect_data(self) -> Dict[str, Any] | None:
        nombre = (self.nombre.text() or "").strip()
        razon = (self.razon_social.text() or "").strip()
        if not nombre and not razon:
            self._set_status("Debes ingresar nombre o razón social.", False)
            return None

        alias = (self.alias.text() or "").strip()
        tipo_value = self.tipo.currentText()
        tipo_custom = (self.tipo_otro.text() or "").strip() if tipo_value == "Otro" else ""

        data = {
            "nombre": nombre,
            "razon_social": razon,
            "alias": alias,
            "tipo": tipo_value,
            "tipo_otro": tipo_custom,
            "direccion": self.direccion.toPlainText().strip(),
            "colonia": (self.colonia.text() or "").strip(),
            "link": (self.link.text() or "").strip(),
            "indicaciones": self.indicaciones.toPlainText().strip(),
            "telefono": (self.telefono.text() or "").strip(),
            "telefono_sec": (self.telefono_sec.text() or "").strip(),
            "contacto": (self.contacto.text() or "").strip(),
            "medio": self.medio.currentText(),
            "tiene_nevera": bool(self.tiene_nevera.isChecked()),
            "capacidad_nevera": (self.capacidad_nevera.text() or "").strip(),
            "permitido_favor": bool(self.permitido_favor.isChecked()),
            "precio_factor": float(self.precio_factor.value()),
        }
        return data

    def _save_client(self) -> None:
        record = self._collect_data()
        if record is None:
            return

        now = datetime.now().isoformat()
        if self.current_client_id:
            record_id = self.current_client_id
            created = self.current_client.get("created_at") if self.current_client else now
        else:
            record_id = f"CLI-{datetime.now().strftime('%Y%m%d-%H%M%S')}"
            created = now

        record.update(
            {
                "id": record_id,
                "created_at": created,
                "updated_at": now,
            }
        )

        add_client(record)
        if not record.get("permitido_favor"):
            clear_client(record_id)
        self._set_status("Cliente guardado correctamente.")
        self._load_clients(select_id=record_id)
        self._populate_form(record)
        self.client_saved.emit(record)

    def _load_clients(self, select_id: str | None = None) -> None:
        clients = get_clients()
        self.list_clients.blockSignals(True)
        self.list_clients.clear()
        selected_item: QListWidgetItem | None = None
        for client in clients:
            item = QListWidgetItem(self._format_client_entry(client))
            item.setData(Qt.ItemDataRole.UserRole, client)
            self.list_clients.addItem(item)
            if select_id and client.get("id") == select_id:
                selected_item = item
        if selected_item is not None:
            self.list_clients.setCurrentItem(selected_item)
        self.list_clients.blockSignals(False)

    def _format_client_entry(self, client: Dict[str, Any]) -> str:
        name = client.get("nombre") or client.get("razon_social") or "Sin nombre"
        alias = client.get("alias")
        tipo = client.get("tipo")
        parts = [name]
        if alias:
            parts.append(f"({alias})")
        if tipo:
            parts.append(f"[{tipo}]")
        return " ".join(parts)

    def _on_client_selected(self, item: QListWidgetItem):
        client = item.data(Qt.ItemDataRole.UserRole) if item else None
        if client:
            self._populate_form(client)

    def _populate_form(self, client: Dict[str, Any]):
        self.current_client = client
        self.current_client_id = client.get("id")
        self.nombre.setText(client.get("nombre", ""))
        self.razon_social.setText(client.get("razon_social", ""))
        self.alias.setText(client.get("alias", ""))
        tipo = client.get("tipo", "Persona")
        idx = self.tipo.findText(tipo)
        if idx == -1:
            idx = 0
        self.tipo.setCurrentIndex(idx)
        self.tipo_otro.setText(client.get("tipo_otro", ""))
        self._update_tipo_otro(self.tipo.currentText())

        self.direccion.setPlainText(client.get("direccion", ""))
        self.colonia.setText(client.get("colonia", ""))
        self.link.setText(client.get("link", ""))
        self.indicaciones.setPlainText(client.get("indicaciones", ""))

        self.telefono.setText(client.get("telefono", ""))
        self.telefono_sec.setText(client.get("telefono_sec", ""))
        self.contacto.setText(client.get("contacto", ""))
        medio_idx = self.medio.findText(client.get("medio", "WhatsApp"))
        if medio_idx == -1:
            medio_idx = 0
        self.medio.setCurrentIndex(medio_idx)

        tiene_nevera = bool(client.get("tiene_nevera"))
        self.tiene_nevera.setChecked(tiene_nevera)
        self.capacidad_nevera.setText(client.get("capacidad_nevera", ""))
        self._toggle_capacidad(tiene_nevera)

        self.permitido_favor.setChecked(bool(client.get("permitido_favor")))
        try:
            factor = float(client.get("precio_factor", 1.0))
        except (TypeError, ValueError):
            factor = 1.0
        self.precio_factor.setValue(factor)

        balances = get_client_balance(self.current_client_id) if self.current_client_id else {}
        if balances:
            resumen = ", ".join(
                f"{pid}: {info.get('quantity', 0):.0f}"
                for pid, info in balances.items()
                if (info or {}).get("quantity", 0) > 0
            )
            if resumen:
                self._set_status(f"Hielo a favor → {resumen}")
            else:
                self._set_status(f"Cliente seleccionado: {client.get('id')}")
        else:
            self._set_status(f"Cliente seleccionado: {client.get('id')}")

    def _reset_form(self):
        self.current_client = None
        self.current_client_id = None
        self.nombre.clear()
        self.razon_social.clear()
        self.alias.clear()
        self.tipo.setCurrentIndex(0)
        self.tipo_otro.clear()
        self.tipo_otro.setVisible(False)
        self.direccion.clear()
        self.colonia.clear()
        self.link.clear()
        self.indicaciones.clear()
        self.telefono.clear()
        self.telefono_sec.clear()
        self.contacto.clear()
        self.medio.setCurrentIndex(0)
        self.tiene_nevera.setChecked(False)
        self.capacidad_nevera.clear()
        self.permitido_favor.setChecked(False)
        self.precio_factor.setValue(1.0)
        self.list_clients.clearSelection()
        self._set_status("Formulario listo para nuevo cliente.")
