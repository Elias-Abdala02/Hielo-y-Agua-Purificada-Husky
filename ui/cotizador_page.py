import io
import re
from datetime import datetime
from typing import Any, Dict

try:
    import qrcode
except ImportError:  # pragma: no cover
    qrcode = None

from PyQt6.QtWidgets import (
    QWidget,
    QLabel,
    QComboBox,
    QSpinBox,
    QDoubleSpinBox,
    QCheckBox,
    QPushButton,
    QGridLayout,
    QLineEdit,
    QTextEdit,
    QDateEdit,
    QTimeEdit,
    QHBoxLayout,
    QVBoxLayout,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QFileDialog,
    QMessageBox,
    QListWidget,
    QListWidgetItem,
)
from PyQt6.QtCore import Qt, QDate, QTime, QTimer, pyqtSignal

from core.pricing import precio_unitario, elegible_envio, costo_envio, get_products, get_time_step
from core.utils import detectar_url
from core.company import load_company
from core.pdf import render_quote_pdf
from core.records import add_quote, get_quotes, get_clients, delete_quote
from .widgets import make_output_row


class CotizadorPage(QWidget):
    quote_saved = pyqtSignal(dict)
    def __init__(self, parent=None):
        super().__init__(parent)
        self.items = {}
        self.company = load_company()
        self.clients_data: list[Dict[str, Any]] = []
        self.current_client_id: str | None = None
        self.current_client_data: Dict[str, Any] | None = None
        self.selected_quote_id: str | None = None
        self.selected_quote_data: Dict[str, Any] | None = None
        self._build_ui()

    def _build_ui(self):
        mv = QVBoxLayout(self)
        mv.setContentsMargins(0, 0, 0, 0)
        mv.setSpacing(12)

        form = QWidget()
        grid = QGridLayout(form)
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(8)
        row = 0
        grid.addWidget(QLabel("Cliente guardado"), row, 0)
        self.cb_client = QComboBox()
        self.cb_client.addItem("(Cliente único)", None)
        self.cb_client.currentIndexChanged.connect(self._on_client_combo_changed)
        grid.addWidget(self.cb_client, row, 1, 1, 3)
        row += 1

        grid.addWidget(QLabel("Nombre / Razón social"), row, 0)
        self.cliente = QLineEdit()
        self.cliente.setPlaceholderText("Nombre del cliente")
        grid.addWidget(self.cliente, row, 1, 1, 3)
        row += 1

        grid.addWidget(QLabel("Teléfono"), row, 0)
        self.telefono = QLineEdit()
        self.telefono.setPlaceholderText("Número de contacto (opcional)")
        grid.addWidget(self.telefono, row, 1, 1, 3)
        row += 1

        grid.addWidget(QLabel("Fecha"), row, 0)
        self.fecha_entrega = QDateEdit()
        self.fecha_entrega.setCalendarPopup(True)
        self.fecha_entrega.setDate(QDate.currentDate())
        grid.addWidget(self.fecha_entrega, row, 1)

        grid.addWidget(QLabel("Hora"), row, 2)
        self.hora_entrega = QTimeEdit()
        self.hora_entrega.setTime(QTime.currentTime())
        self.hora_entrega.setDisplayFormat("HH:mm")
        self._last_minutes = self._total_minutes(self.hora_entrega.time())
        self.hora_entrega.timeChanged.connect(self._snap_time_step)
        grid.addWidget(self.hora_entrega, row, 3)
        row += 1

        grid.addWidget(QLabel("Dirección / Link"), row, 0)
        self.direccion = QTextEdit()
        self.direccion.setPlaceholderText(
            "Pega la dirección o un link de Google Maps/Waze"
        )
        self.direccion.textChanged.connect(self._on_direccion_changed)
        grid.addWidget(self.direccion, row, 1, 1, 3)
        row += 1

        self.lbl_dir_status = QLabel(
            "<small style='color:#666'>Ingresar dirección o link…</small>"
        )
        grid.addWidget(self.lbl_dir_status, row, 0, 1, 4)
        row += 1

        grid.addWidget(QLabel("Producto"), row, 0)
        # Llenado dinámico desde config
        self.producto = QComboBox()
        self.reload_products_into_combo()
        self.producto.currentIndexChanged.connect(self._refresh)
        grid.addWidget(self.producto, row, 1)

        grid.addWidget(QLabel("Cantidad"), row, 2)
        self.cantidad = QSpinBox()
        self.cantidad.setRange(1, 100000)
        self.cantidad.setValue(10)
        self.cantidad.valueChanged.connect(self._refresh)
        grid.addWidget(self.cantidad, row, 3)
        row += 1

        items_actions = QHBoxLayout()
        self.btn_add_item = QPushButton("Agregar al pedido")
        self.btn_add_item.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_add_item.clicked.connect(self._add_current_item)
        items_actions.addWidget(self.btn_add_item)
        self.btn_remove_item = QPushButton("Quitar seleccionado")
        self.btn_remove_item.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_remove_item.setEnabled(False)
        self.btn_remove_item.clicked.connect(self._remove_selected_item)
        items_actions.addWidget(self.btn_remove_item)
        items_actions.addStretch(1)
        grid.addLayout(items_actions, row, 0, 1, 4)
        row += 1

        self.tbl_items = QTableWidget(0, 4)
        self.tbl_items.setHorizontalHeaderLabels(
            ["Producto", "Cantidad", "Precio unitario ($)", "Subtotal ($)"]
        )
        self.tbl_items.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeMode.Stretch
        )
        self.tbl_items.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeMode.ResizeToContents
        )
        self.tbl_items.horizontalHeader().setSectionResizeMode(
            2, QHeaderView.ResizeMode.ResizeToContents
        )
        self.tbl_items.horizontalHeader().setSectionResizeMode(
            3, QHeaderView.ResizeMode.ResizeToContents
        )
        self.tbl_items.verticalHeader().setVisible(False)
        self.tbl_items.setAlternatingRowColors(True)
        self.tbl_items.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tbl_items.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.tbl_items.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tbl_items.itemSelectionChanged.connect(self._update_remove_button)
        grid.addWidget(self.tbl_items, row, 0, 1, 4)
        row += 1

        grid.addWidget(QLabel("Distancia (km)"), row, 0)
        self.km = QDoubleSpinBox()
        self.km.setRange(0.0, 10000.0)
        self.km.setDecimals(2)
        self.km.setSingleStep(0.5)
        self.km.valueChanged.connect(self._refresh)
        grid.addWidget(self.km, row, 1)

        self.chk_envio = QCheckBox("Solicitar envío a domicilio")
        self.chk_envio.stateChanged.connect(self._refresh)
        grid.addWidget(self.chk_envio, row, 2, 1, 2)
        row += 1

        self.out_unitario = make_output_row(grid, row, "Precio unitario ($)")
        row += 1
        self.out_subtotal = make_output_row(grid, row, "Subtotal ($)")
        row += 1
        self.out_envio = make_output_row(grid, row, "Envío ($)")
        row += 1
        self.out_total = make_output_row(grid, row, "Total ($)")
        row += 1

        actions = QHBoxLayout()
        self.btn_update = QPushButton("Guardar cambios")
        self.btn_update.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_update.setEnabled(False)
        self.btn_update.clicked.connect(self._update_quote_record)
        actions.addWidget(self.btn_update)

        self.btn_generate = QPushButton("Generar cotización")
        self.btn_generate.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_generate.clicked.connect(self._generate_quote_pdf)
        actions.addWidget(self.btn_generate)
        self.btn_clear = QPushButton("Limpiar")
        self.btn_clear.clicked.connect(self._limpiar)
        actions.addWidget(self.btn_clear)
        actions.addStretch(1)
        grid.addLayout(actions, row, 0, 1, 4)
        row += 1

        self.lbl_status = QLabel("")
        grid.addWidget(self.lbl_status, row, 0, 1, 4)
        row += 1

        nota = (
            "<small style='color:#666'>Reglas de envío: desde 10 bolsas o 3 bolsones. "
            "$20 hasta 3 km, +$10 por km adicional.</small>"
        )
        grid.addWidget(QLabel(nota), row, 0, 1, 4, alignment=Qt.AlignmentFlag.AlignLeft)

        mv.addWidget(form)

        history_widget = QWidget()
        history_layout = QVBoxLayout(history_widget)
        history_layout.setContentsMargins(0, 0, 0, 0)
        history_layout.setSpacing(6)
        lbl_history = QLabel("Cotizaciones guardadas")
        lbl_history.setStyleSheet("color:#444;font-weight:bold;")
        history_layout.addWidget(lbl_history)

        search_layout = QHBoxLayout()
        self.list_search = QLineEdit()
        self.list_search.setPlaceholderText("Buscar cotización...")
        self.list_search.textChanged.connect(self._filter_quotes)
        search_layout.addWidget(self.list_search)
        history_layout.addLayout(search_layout)

        self.list_quotes = QListWidget()
        self.list_quotes.setSelectionMode(QListWidget.SelectionMode.SingleSelection)
        self.list_quotes.setMaximumHeight(220)
        self.list_quotes.setAlternatingRowColors(True)
        self.list_quotes.itemClicked.connect(self._on_quote_item_clicked)
        history_layout.addWidget(self.list_quotes)

        self.btn_delete_quote = QPushButton("Eliminar cotización")
        self.btn_delete_quote.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_delete_quote.setEnabled(False)
        self.btn_delete_quote.clicked.connect(self._delete_selected_quote)
        history_layout.addWidget(self.btn_delete_quote)
        mv.addWidget(history_widget)

        self._load_clients_combo()
        self._load_quotes_list()
        self._refresh()

    def reload_products_into_combo(self):
        current = self.producto.currentText() if hasattr(self, "producto") else ""
        self.producto.clear()
        names = [p["name"] for p in get_products()]
        self.producto.addItems(names or ["(Sin productos)"])
        if current in names:
            self.producto.setCurrentText(current)
        valid_names = set(names)
        self.items = {prod: qty for prod, qty in self.items.items() if prod in valid_names}
        if hasattr(self, "tbl_items"):
            self._rebuild_items_table()
        if hasattr(self, "out_subtotal"):
            self._refresh()

    def reload_company_info(self):
        self.company = load_company()

    def refresh_clients(self, select_id: str | None = None):
        if select_id is None:
            select_id = self.current_client_id
        self._load_clients_combo(select_id=select_id)

    def _toggle_sidebar(self):
        # kept in window; placeholder if needed
        pass

    # now using make_output_row from ui.widgets

    def _on_direccion_changed(self):
        url = detectar_url(self.direccion.toPlainText().strip())
        if url:
            self.lbl_dir_status.setText(
                f"<small style='color:#0a7'>Link detectado ✓ → <code>{url}</code></small>"
            )
        else:
            self.lbl_dir_status.setText(
                "<small style='color:#666'>Dirección libre (sin link).</small>"
            )

    def _total_minutes(self, t: QTime) -> int:
        return t.hour() * 60 + t.minute()

    def _snap_time_step(self, t: QTime):
        new_total = self._total_minutes(t)
        old_total = getattr(self, "_last_minutes", new_total)
        diff = (new_total - old_total + 720) % (24 * 60) - 720
        step = get_time_step()
        snapped = (
            ((new_total + step - 1) // step) * step
            if diff >= 0
            else (new_total // step) * step
        )
        snapped %= 24 * 60
        if snapped != new_total:
            h, m = divmod(snapped, 60)
            self.hora_entrega.blockSignals(True)
            self.hora_entrega.setTime(QTime(h, m))
            self.hora_entrega.blockSignals(False)
            new_total = snapped
        self._last_minutes = new_total

    def _compute_order_details(self):
        details = []
        subtotal = 0.0
        any_eligible = False
        factor = self._current_price_factor()
        for prod, qty in self.items.items():
            unit = precio_unitario(prod, qty) * factor
            line_total = unit * qty
            details.append((prod, qty, unit, line_total))
            subtotal += line_total
            if not elegible_envio(prod, qty):
                continue
            any_eligible = True
        can_ship = bool(self.items) and any_eligible
        return details, subtotal, can_ship

    def _rebuild_items_table(self):
        if not hasattr(self, "tbl_items"):
            return
        details, _, _ = self._compute_order_details()
        self.tbl_items.setRowCount(0)
        for row, (prod, qty, unit, line_total) in enumerate(details):
            self.tbl_items.insertRow(row)

            item_prod = QTableWidgetItem(prod)
            item_prod.setData(Qt.ItemDataRole.UserRole, prod)
            self.tbl_items.setItem(row, 0, item_prod)

            item_qty = QTableWidgetItem(str(qty))
            item_qty.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.tbl_items.setItem(row, 1, item_qty)

            item_unit = QTableWidgetItem(f"{unit:,.2f}")
            item_unit.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.tbl_items.setItem(row, 2, item_unit)

            item_total = QTableWidgetItem(f"{line_total:,.2f}")
            item_total.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.tbl_items.setItem(row, 3, item_total)
        self._update_remove_button()

    def _update_remove_button(self):
        if not hasattr(self, "btn_remove_item"):
            return
        selection = self.tbl_items.selectionModel() if hasattr(self, "tbl_items") else None
        has_selection = bool(selection and selection.hasSelection())
        self.btn_remove_item.setEnabled(has_selection)

    def _format_client_display(self, client: Dict[str, Any]) -> str:
        name = client.get("nombre") or client.get("razon_social") or client.get("alias") or client.get("id") or "Cliente"
        alias = client.get("alias")
        tipo = client.get("tipo")
        parts = [name]
        if alias and alias != name:
            parts.append(f"({alias})")
        if tipo:
            parts.append(f"[{tipo}]")
        return " ".join(parts)

    def _client_name_from_data(self, client: Dict[str, Any] | None) -> str:
        if not client:
            return ""
        for key in ("nombre", "razon_social", "alias", "id"):
            value = client.get(key)
            if value:
                return str(value)
        return ""

    def _resolve_client_name(self) -> str:
        typed = (self.cliente.text() or "").strip()
        if typed:
            return typed
        record_name = self._client_name_from_data(self.current_client_data)
        return record_name or "Cliente único"

    def _normalize_phone(self, value: Any) -> str:
        if value is None:
            return ""
        if isinstance(value, dict):
            number = str(value.get("number") or "").strip()
            label = str(value.get("label") or "").strip()
            if number and label:
                return f"{label}: {number}"
            return number or label
        if isinstance(value, (list, tuple)):
            for item in value:
                normalized = self._normalize_phone(item)
                if normalized:
                    return normalized
            return ""
        return str(value).strip()

    def _current_price_factor(self) -> float:
        if not self.current_client_data:
            return 1.0
        try:
            factor = float(self.current_client_data.get("precio_factor", 1.0) or 1.0)
        except (TypeError, ValueError):
            factor = 1.0
        if factor <= 0:
            return 1.0
        return factor

    def _resolve_client_phone(self) -> str:
        typed = self._normalize_phone(self.telefono.text())
        if typed:
            return typed
        if self.current_client_data:
            for key in ("telefono", "telefono_sec"):
                value = self.current_client_data.get(key)
                normalized = self._normalize_phone(value)
                if normalized:
                    return normalized
        return ""

    def _load_clients_combo(self, select_id: str | None = None):
        if not hasattr(self, "cb_client"):
            return
        self.clients_data = get_clients()
        self.cb_client.blockSignals(True)
        self.cb_client.clear()
        self.cb_client.addItem("(Cliente único)", None)
        selected_index = 0
        for idx, client in enumerate(self.clients_data, start=1):
            self.cb_client.addItem(self._format_client_display(client), client)
            if select_id and client.get("id") == select_id:
                selected_index = idx
        self.cb_client.setCurrentIndex(selected_index)
        self.cb_client.blockSignals(False)
        self._on_client_combo_changed(self.cb_client.currentIndex())

    def _on_client_combo_changed(self, index: int):
        if not hasattr(self, "cb_client"):
            return
        prev_id = getattr(self, "current_client_id", None)
        data = self.cb_client.itemData(index)
        if isinstance(data, dict):
            self.current_client_id = data.get("id")
            self.current_client_data = data
            display_name = self._client_name_from_data(data)
            phone = self._normalize_phone(data.get("telefono") or data.get("telefono_sec"))
            self.cliente.blockSignals(True)
            self.cliente.setText(display_name)
            self.cliente.blockSignals(False)
            self.telefono.blockSignals(True)
            self.telefono.setText(phone)
            self.telefono.blockSignals(False)
            self.cliente.setReadOnly(True)
            self.telefono.setReadOnly(True)
        else:
            self.current_client_id = None
            self.current_client_data = None
            self.cliente.setReadOnly(False)
            self.telefono.setReadOnly(False)
            if prev_id:
                self.cliente.clear()
                self.telefono.clear()
        self._refresh()

    def _add_current_item(self):
        prod = self.producto.currentText()
        if not prod or prod == "(Sin productos)":
            return
        qty = int(self.cantidad.value())
        if qty <= 0:
            return
        self.items[prod] = qty
        self.selected_quote_id = None
        self.selected_quote_data = None
        if hasattr(self, "btn_update"):
            self.btn_update.setEnabled(False)
        if hasattr(self, "btn_delete_quote"):
            self.btn_delete_quote.setEnabled(False)
        self._rebuild_items_table()
        self._refresh()

    def _remove_selected_item(self):
        if not hasattr(self, "tbl_items"):
            return
        row = self.tbl_items.currentRow()
        if row < 0:
            return
        prod_item = self.tbl_items.item(row, 0)
        if not prod_item:
            return
        prod = prod_item.data(Qt.ItemDataRole.UserRole) or prod_item.text()
        if prod in self.items:
            del self.items[prod]
        self.selected_quote_id = None
        self.selected_quote_data = None
        if hasattr(self, "btn_update"):
            self.btn_update.setEnabled(False)
        if hasattr(self, "btn_delete_quote"):
            self.btn_delete_quote.setEnabled(False)
        self._rebuild_items_table()
        self._refresh()

    def _limpiar(self):
        self.cliente.clear()
        self.fecha_entrega.setDate(QDate.currentDate())
        now = QTime.currentTime()
        self.hora_entrega.setTime(now)
        self._last_minutes = self._total_minutes(now)
        self.direccion.clear()
        self.producto.setCurrentIndex(0)
        self.cantidad.setValue(10)
        self.km.setValue(0.0)
        self.chk_envio.setChecked(False)
        self.items.clear()
        self._rebuild_items_table()
        if hasattr(self, "cb_client"):
            self.cb_client.blockSignals(True)
            self.cb_client.setCurrentIndex(0)
            self.cb_client.blockSignals(False)
        self.cliente.setReadOnly(False)
        self.telefono.setReadOnly(False)
        self.telefono.clear()
        self.current_client_id = None
        self.current_client_data = None
        self._refresh()
        if hasattr(self, "list_quotes"):
            self.list_quotes.clearSelection()
        self.selected_quote_id = None
        self.selected_quote_data = None
        if hasattr(self, "btn_update"):
            self.btn_update.setEnabled(False)
        if hasattr(self, "btn_delete_quote"):
            self.btn_delete_quote.setEnabled(False)
        self._show_status("")

    def _extract_address_lines(self, raw: str) -> list[str]:
        if not raw:
            return []
        matches = re.findall(r"\[(.*?)\]", raw, flags=re.DOTALL)
        lines: list[str] = []
        for match in matches:
            cleaned = " ".join(
                part.strip() for part in match.splitlines() if part.strip()
            )
            if cleaned:
                lines.append(cleaned)
        return lines

    def _generate_quote_pdf(self):
        details, subtotal, can_ship = self._compute_order_details()
        if not details:
            self._show_status("<small style='color:#c00'>Agrega al menos un producto.</small>")
            return

        cliente = self._resolve_client_name()
        suggested_name = cliente.strip().replace(" ", "_") or "cotizacion"
        fecha_str = self.fecha_entrega.date().toString("yyyyMMdd")
        default_path = f"{suggested_name}_{fecha_str}.pdf"
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Guardar cotización",
            default_path,
            "PDF (*.pdf)",
        )
        if not file_path:
            self._show_status("<small style='color:#666'>Guardado cancelado.</small>")
            return
        if not file_path.lower().endswith(".pdf"):
            file_path += ".pdf"

        dist = float(self.km.value())
        envio_ok = self.chk_envio.isChecked() and can_ship
        envio_cost = costo_envio(dist) if envio_ok else 0.0
        total = subtotal + envio_cost

        fecha = self.fecha_entrega.date().toString("dd/MM/yyyy")
        hora = self.hora_entrega.time().toString("HH:mm")
        direccion = (self.direccion.toPlainText() or "").strip()
        url = detectar_url(direccion)
        direccion_text = direccion.replace(url, "").strip() if url else direccion
        phone = self._resolve_client_phone()

        now = datetime.now()
        fecha_generada = now.strftime("%d/%m/%Y %H:%M")
        quote_number = now.strftime("COT-%Y%m%d-%H%M")

        company_cfg = self.company or {}
        company_payload = {
            "name": (company_cfg.get("name") or "").strip(),
            "address_lines": self._extract_address_lines(company_cfg.get("address", "")),
            "phones": [],
            "emails": [],
            "custom_fields": [],
            "notes": (company_cfg.get("notes") or "").strip(),
        }

        for phone in company_cfg.get("phones", []):
            if not phone.get("include"):
                continue
            number = (phone.get("number") or "").strip()
            if not number:
                continue
            label = (phone.get("label") or "").strip()
            entry = f"{label}: {number}" if label else number
            company_payload["phones"].append(entry)

        for email in company_cfg.get("emails", []):
            if not email.get("include"):
                continue
            addr = (email.get("email") or "").strip()
            if not addr:
                continue
            label = (email.get("label") or "").strip()
            entry = f"{label}: {addr}" if label else addr
            company_payload["emails"].append(entry)

        for field in company_cfg.get("custom_fields", []):
            if not field.get("include"):
                continue
            label = (field.get("label") or "").strip()
            value = (field.get("value") or "").strip()
            if not (label or value):
                continue
            company_payload["custom_fields"].append((label, value))

        cliente_display = cliente or "Consumidor final"
        meta_rows = [
            ("Cotización #", quote_number),
            ("Fecha de emisión", fecha_generada),
            ("Cliente", cliente_display),
            ("Entrega", f"{fecha} {hora}"),
        ]
        if phone:
            meta_rows.append(("Teléfono", phone))

        location_lines: list[str] = []
        if direccion_text:
            location_lines.append(direccion_text)
        if url:
            location_lines.append("Escanear el código QR")
        if location_lines:
            meta_rows.append(("Ubicación", "\n".join(location_lines)))
        if dist > 0:
            meta_rows.append(("Distancia", f"{dist:.2f} km"))

        items_payload = [
            {
                "product": prod,
                "quantity": qty,
                "unit_price": unit,
                "line_total": line_total,
            }
            for prod, qty, unit, line_total in details
        ]

        totals_payload = {
            "subtotal": subtotal,
            "shipping": envio_cost if envio_ok else None,
            "total": total,
        }

        qr_png = None
        qr_hint = None
        if url and qrcode is not None:
            try:
                qr = qrcode.QRCode(version=2, box_size=6, border=2)
                qr.add_data(url)
                qr.make(fit=True)
                img = qr.make_image(fill_color="black", back_color="white")
                buffer = io.BytesIO()
                img.save(buffer, format="PNG")
                qr_png = buffer.getvalue()
                qr_hint = "\n".join(location_lines) if location_lines else None
            except Exception:
                qr_png = None
                qr_hint = None

        try:
            render_quote_pdf(
                file_path,
                company=company_payload,
                meta_rows=meta_rows,
                items=items_payload,
                totals=totals_payload,
                qr_png=qr_png,
                qr_caption="Ubicación" if qr_png else None,
                qr_hint=qr_hint if qr_png else None,
            )
        except Exception as exc:
            QMessageBox.critical(self, "Error", f"No se pudo generar el PDF:\n{exc}")
            self._show_status("<small style='color:#c00'>Error al generar PDF.</small>")
            return

        quote_record = {
            "id": quote_number,
            "created_at": now.isoformat(),
            "client": cliente,
            "client_id": self.current_client_id,
            "client_phone": phone,
            "delivery_date": self.fecha_entrega.date().toString("yyyy-MM-dd"),
            "delivery_time": self.hora_entrega.time().toString("HH:mm"),
            "address_input": direccion,
            "url": url,
            "distance_km": dist,
            "shipping_enabled": bool(envio_ok),
            "shipping_cost": envio_cost if envio_ok else 0.0,
            "subtotal": subtotal,
            "total": total,
            "items": items_payload,
            "pdf_path": file_path,
            "sales": [],
        }
        stored = add_quote(quote_record)
        self.current_client_id = stored.get("client_id")
        if hasattr(self, "cb_client"):
            self._load_clients_combo(select_id=self.current_client_id)
        self.selected_quote_id = stored["id"]
        self.selected_quote_data = stored
        self._load_quotes_list(select_id=stored["id"])
        self.quote_saved.emit(stored)

        QMessageBox.information(self, "Cotización generada", f"Se guardó la cotización en:\n{file_path}")
        self._show_status(
            "<small style='color:#0a7'>Cotización guardada en PDF.</small>"
        )

    def _format_quote_entry(self, quote: Dict[str, Any]) -> str:
        quote_id = quote.get("id") or "—"
        client = quote.get("client") or "Sin cliente"
        total = quote.get("total")
        try:
            total_val = float(total) if total is not None else 0.0
        except (TypeError, ValueError):
            total_val = 0.0
        total_str = f"$ {total_val:,.2f}"
        sales_count = len(quote.get("sales", [])) if isinstance(quote.get("sales"), list) else 0
        sales_suffix = f" • {sales_count} venta(s)" if sales_count else ""
        return f"{quote_id} • {client} • {total_str}{sales_suffix}"

    def _load_quotes_list(self, select_id: str | None = None):
        if not hasattr(self, "list_quotes"):
            return
        quotes = get_quotes()
        self.list_quotes.blockSignals(True)
        self.list_quotes.clear()
        selected_item = None
        for quote in quotes:
            item = QListWidgetItem(self._format_quote_entry(quote))
            item.setData(Qt.ItemDataRole.UserRole, quote)
            self.list_quotes.addItem(item)
            if select_id and quote.get("id") == select_id:
                selected_item = item
        if selected_item is not None:
            self.list_quotes.setCurrentItem(selected_item)
        self.list_quotes.blockSignals(False)
        has_selection = selected_item is not None
        if hasattr(self, "btn_update"):
            self.btn_update.setEnabled(has_selection)
        if hasattr(self, "btn_delete_quote"):
            self.btn_delete_quote.setEnabled(has_selection)
        if not has_selection:
            self.selected_quote_id = None
            self.selected_quote_data = None
        if hasattr(self, "list_search"):
            self._filter_quotes(self.list_search.text())
        self._refresh()

    def _on_quote_item_clicked(self, item: QListWidgetItem):
        quote = item.data(Qt.ItemDataRole.UserRole) if item else None
        if quote:
            self._populate_from_quote(quote)

    def _populate_from_quote(self, quote: Dict[str, Any]):
        self.selected_quote_id = quote.get("id")
        self.selected_quote_data = quote
        client_id = quote.get("client_id")
        self._load_clients_combo(select_id=client_id)
        quote_client_name = quote.get("client", "")
        quote_phone = quote.get("client_phone", "")
        if client_id:
            if quote_client_name:
                self.cliente.blockSignals(True)
                self.cliente.setText(quote_client_name)
                self.cliente.blockSignals(False)
            if quote_phone:
                self.telefono.blockSignals(True)
                self.telefono.setText(self._normalize_phone(quote_phone))
                self.telefono.blockSignals(False)
            self.cliente.setReadOnly(True)
            self.telefono.setReadOnly(True)
        else:
            self.cliente.setReadOnly(False)
            self.telefono.setReadOnly(False)
            self.cliente.setText(quote_client_name)
            self.telefono.setText(quote_phone)

        date_str = quote.get("delivery_date") or ""
        qdate = QDate.fromString(date_str, "yyyy-MM-dd")
        if qdate.isValid():
            self.fecha_entrega.setDate(qdate)

        time_str = quote.get("delivery_time") or ""
        qtime = QTime.fromString(time_str, "HH:mm")
        if qtime.isValid():
            self.hora_entrega.blockSignals(True)
            self.hora_entrega.setTime(qtime)
            self.hora_entrega.blockSignals(False)
            self._last_minutes = self._total_minutes(qtime)

        address_text = quote.get("address_input") or quote.get("address") or ""
        self.direccion.blockSignals(True)
        self.direccion.setPlainText(address_text)
        self.direccion.blockSignals(False)
        self._on_direccion_changed()

        distance = quote.get("distance_km")
        try:
            distance_val = float(distance) if distance is not None else 0.0
        except (TypeError, ValueError):
            distance_val = 0.0
        self.km.blockSignals(True)
        self.km.setValue(distance_val)
        self.km.blockSignals(False)

        shipping_enabled = bool(quote.get("shipping_enabled"))
        self.chk_envio.blockSignals(True)
        self.chk_envio.setChecked(shipping_enabled)
        self.chk_envio.blockSignals(False)

        self.items = {}
        for item in quote.get("items", []):
            prod = item.get("product")
            qty = item.get("quantity", 0)
            if not prod:
                continue
            try:
                qty_val = int(qty)
            except (TypeError, ValueError):
                qty_val = 0
            if qty_val > 0:
                self.items[prod] = qty_val

        self._rebuild_items_table()
        self._refresh()
        if hasattr(self, "btn_update"):
            self.btn_update.setEnabled(True)
        if hasattr(self, "btn_delete_quote"):
            self.btn_delete_quote.setEnabled(True)

    def _update_quote_record(self):
        if not self.selected_quote_data:
            self._show_status("<small style='color:#c00'>Selecciona una cotización para actualizar.</small>")
            return
        details, subtotal, can_ship = self._compute_order_details()
        if not details:
            self._show_status("<small style='color:#c00'>Agrega al menos un producto.</small>")
            return

        dist = float(self.km.value())
        envio_ok = self.chk_envio.isChecked() and can_ship
        envio_cost = costo_envio(dist) if envio_ok else 0.0
        total = subtotal + envio_cost

        cliente = self._resolve_client_name()
        phone = self._resolve_client_phone()
        direccion = (self.direccion.toPlainText() or "").strip()
        url = detectar_url(direccion)
        direccion_text = direccion.replace(url, "").strip() if url else direccion

        items_payload = [
            {
                "product": prod,
                "quantity": qty,
                "unit_price": unit,
                "line_total": line_total,
            }
            for prod, qty, unit, line_total in details
        ]

        existing = dict(self.selected_quote_data)
        now = datetime.now()
        existing.update(
            {
                "client": cliente,
                "client_id": self.current_client_id,
                "client_phone": phone,
                "delivery_date": self.fecha_entrega.date().toString("yyyy-MM-dd"),
                "delivery_time": self.hora_entrega.time().toString("HH:mm"),
                "address_input": direccion,
                "url": url,
                "distance_km": dist,
                "shipping_enabled": bool(envio_ok),
                "shipping_cost": envio_cost if envio_ok else 0.0,
                "subtotal": subtotal,
                "total": total,
                "items": items_payload,
                "updated_at": now.isoformat(),
            }
        )
        existing.setdefault("sales", self.selected_quote_data.get("sales", []))
        stored = add_quote(existing)
        self.current_client_id = stored.get("client_id")
        if hasattr(self, "cb_client"):
            self._load_clients_combo(select_id=self.current_client_id)
        self.selected_quote_data = stored
        self.selected_quote_id = stored.get("id")
        self._load_quotes_list(select_id=self.selected_quote_id)
        self._show_status("<small style='color:#0a7'>Cotización actualizada.</small>")
        self.quote_saved.emit(stored)

    def _delete_selected_quote(self):
        if not self.selected_quote_id:
            self._show_status("<small style='color:#c00'>Selecciona una cotización para eliminar.</small>")
            return
        quote_id = self.selected_quote_id
        delete_quote(quote_id)
        self._load_quotes_list()
        self._limpiar()
        self._show_status("<small style='color:#0a7'>Cotización eliminada.</small>")
        self.quote_saved.emit({"id": quote_id})

    def _show_status(self, html: str):
        self.lbl_status.setText(html)
        if html:
            QTimer.singleShot(2000, lambda: self.lbl_status.setText(""))

    def _refresh(self):
        prod = self.producto.currentText()
        qty = int(self.cantidad.value())
        factor = self._current_price_factor()
        p_unit = (precio_unitario(prod, qty) * factor) if prod else 0.0
        self.out_unitario.setText(f"{p_unit:,.2f}")

        details, subtotal, can_ship = self._compute_order_details()
        if can_ship:
            self.chk_envio.setEnabled(True)
        else:
            self.chk_envio.setChecked(False)
            self.chk_envio.setEnabled(False)
        dist = float(self.km.value())
        envio = costo_envio(dist) if self.chk_envio.isChecked() and can_ship else 0.0
        total = subtotal + envio
        self.out_subtotal.setText(f"{subtotal:,.2f}")
        self.out_envio.setText(f"{envio:,.2f}")
        self.out_total.setText(f"{total:,.2f}")
        if hasattr(self, "btn_generate"):
            self.btn_generate.setEnabled(bool(details))

    def _filter_quotes(self, text: str) -> None:
        text = (text or '').strip().lower()
        for i in range(self.list_quotes.count()):
            item = self.list_quotes.item(i)
            visible = not text or text in item.text().lower()
            item.setHidden(not visible)
