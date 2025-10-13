import base64
import html
import io
from datetime import datetime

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
)
from PyQt6.QtCore import Qt, QDate, QTime, QTimer, QMarginsF
from PyQt6.QtGui import QTextDocument, QPageLayout
from PyQt6.QtPrintSupport import QPrinter

from core.pricing import precio_unitario, elegible_envio, costo_envio, TIME_STEP_MIN, get_products
from core.utils import detectar_url
from core.company import load_company
from .widgets import make_output_row


class CotizadorPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.items = {}
        self.company = load_company()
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
        grid.addWidget(
            QLabel("<div style='color:#555'>Bolsas 5 kg y Bolsones</div>"), row, 0, 1, 4
        )
        row += 1

        grid.addWidget(QLabel("Cliente"), row, 0)
        self.cliente = QLineEdit()
        self.cliente.setPlaceholderText("Nombre del cliente")
        grid.addWidget(self.cliente, row, 1, 1, 3)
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
        step = TIME_STEP_MIN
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
        for prod, qty in self.items.items():
            unit = precio_unitario(prod, qty)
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

    def _add_current_item(self):
        prod = self.producto.currentText()
        if not prod or prod == "(Sin productos)":
            return
        qty = int(self.cantidad.value())
        if qty <= 0:
            return
        self.items[prod] = qty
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
        self._refresh()
        self._show_status("")

    def _generate_quote_pdf(self):
        details, subtotal, _ = self._compute_order_details()
        if not details:
            self._show_status("<small style='color:#c00'>Agrega al menos un producto.</small>")
            return

        cliente = (self.cliente.text() or "").strip()
        suggested_name = cliente if cliente else "cotizacion"
        fecha_str = self.fecha_entrega.date().toString("yyyyMMdd")
        default_path = f"{suggested_name}_{fecha_str}.pdf"
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Guardar cotización",
            default_path,
            "PDF (*.pdf)"
        )
        if not file_path:
            self._show_status("<small style='color:#666'>Guardado cancelado.</small>")
            return
        if not file_path.lower().endswith(".pdf"):
            file_path += ".pdf"

        dist = float(self.km.value())
        _, _, can_ship = self._compute_order_details()
        envio_ok = self.chk_envio.isChecked() and can_ship
        envio_cost = costo_envio(dist) if envio_ok else 0.0
        total = subtotal + envio_cost

        fecha = self.fecha_entrega.date().toString("dd/MM/yyyy")
        hora = self.hora_entrega.time().toString("HH:mm")
        direccion = (self.direccion.toPlainText() or "").strip()
        url = detectar_url(direccion)

        company = self.company or {}
        company_name = html.escape(company.get("name", ""))
        company_address = html.escape(company.get("address", ""))
        phones = [
            f"{html.escape(p.get('label', ''))}: {html.escape(p.get('number', ''))}"
            if p.get("label")
            else html.escape(p.get("number", ""))
            for p in company.get("phones", [])
            if p.get("include") and p.get("number")
        ]
        emails = [
            f"{html.escape(e.get('label', ''))}: {html.escape(e.get('email', ''))}"
            if e.get("label")
            else html.escape(e.get("email", ""))
            for e in company.get("emails", [])
            if e.get("include") and e.get("email")
        ]
        custom_fields = [
            (html.escape(f.get("label", "")), html.escape(f.get("value", "")))
            for f in company.get("custom_fields", [])
            if f.get("include") and f.get("value")
        ]
        notes = html.escape(company.get("notes", ""))

        phones_html = "<br>".join(phones) if phones else "—"
        emails_html = "<br>".join(emails) if emails else "—"
        custom_html = "".join(
            f"<p><strong>{label}:</strong> {value}</p>"
            for label, value in custom_fields
            if label or value
        )

        direccion_display = html.escape(direccion) if direccion else "—"
        if url:
            direccion_label = "Link"
            direccion_display = f"<a href='{html.escape(url)}'>{direccion_display}</a>"
        else:
            direccion_label = "Dirección"

        qr_section = ""
        if url and qrcode is not None:
            try:
                qr = qrcode.QRCode(version=1, box_size=6, border=2)
                qr.add_data(url)
                qr.make(fit=True)
                img = qr.make_image(fill_color="black", back_color="white")
                buffer = io.BytesIO()
                img.save(buffer, format="PNG")
                encoded = base64.b64encode(buffer.getvalue()).decode("ascii")
                qr_section = f"""
                    <div class='qr'>
                        <p>Código QR</p>
                        <img src='data:image/png;base64,{encoded}' alt='QR Link' />
                    </div>
                """
            except Exception:
                qr_section = ""
        elif url:
            qr_section = ""

        rows_html = "".join(
            f"<tr>"
            f"<td>{html.escape(prod)}</td>"
            f"<td class='num'>{qty}</td>"
            f"<td class='num'>$ {unit:,.2f}</td>"
            f"<td class='num'>$ {line_total:,.2f}</td>"
            f"</tr>"
            for prod, qty, unit, line_total in details
        )

        fecha_generada = datetime.now().strftime("%d/%m/%Y %H:%M")
        cliente_html = html.escape(cliente) if cliente else "Consumidor final"

        html_doc = f"""
        <html>
        <head>
            <meta charset="utf-8" />
            <style>
                body {{ font-family: 'Helvetica', 'Arial', sans-serif; font-size: 11pt; color:#222; }}
                .header {{ display:flex; justify-content:space-between; border-bottom:1px solid #ccc; padding-bottom:10px; margin-bottom:20px; }}
                .company h1 {{ margin:0; font-size:20pt; }}
                .company p {{ margin:2px 0; }}
                .client-info, .totals {{ margin-top:15px; }}
                table.items {{ width:100%; border-collapse:collapse; margin-top:10px; }}
                table.items th {{ text-align:left; background:#f2f2f6; padding:6px; border-bottom:1px solid #ddd; }}
                table.items td {{ padding:6px; border-bottom:1px solid #eee; }}
                .num {{ text-align:right; }}
                .totals table {{ width: 50%; float:right; border-collapse:collapse; }}
                .totals td {{ padding:4px 8px; border-bottom:1px solid #eee; }}
                .totals tr:last-child td {{ font-weight:bold; border-top:1px solid #ccc; border-bottom:none; }}
                .footer {{ margin-top:40px; font-size:10pt; color:#555; }}
                .contact span {{ display:block; }}
                .qr {{ text-align:center; margin-top:10px; }}
                .qr img {{ width:140px; height:140px; }}
            </style>
        </head>
        <body>
            <div class="header">
                <div class="company">
                    <h1>{company_name or "Cotización"}</h1>
                    <p><strong>Dirección:</strong> {company_address or "—"}</p>
                    <p><strong>Teléfono(s):</strong> {phones_html}</p>
                    <p><strong>Email(s):</strong> {emails_html}</p>
                    {'<p><strong>Notas:</strong> ' + notes + '</p>' if notes else ''}
                    {custom_html}
                </div>
                <div class="meta">
                    <p><strong>Fecha de emisión:</strong> {fecha_generada}</p>
                    <p><strong>Cliente:</strong> {cliente_html}</p>
                    <p><strong>Entrega:</strong> {fecha} {hora}</p>
                    <p><strong>{direccion_label}:</strong> {direccion_display}</p>
                    <p><strong>Distancia:</strong> {dist:.2f} km</p>
                    {qr_section}
                </div>
            </div>
            <h2>Detalle de productos</h2>
            <table class="items">
                <thead>
                    <tr>
                        <th>Producto</th>
                        <th>Cantidad</th>
                        <th>Precio unitario</th>
                        <th>Subtotal</th>
                    </tr>
                </thead>
                <tbody>
                    {rows_html}
                </tbody>
            </table>
            <div class="totals">
                <table>
                    <tr>
                        <td>Subtotal</td>
                        <td class="num">$ {subtotal:,.2f}</td>
                    </tr>
                    <tr>
                        <td>Envío</td>
                        <td class="num">{'$ ' + format(envio_cost, ',.2f') if envio_ok else 'N/A'}</td>
                    </tr>
                    <tr>
                        <td>Total</td>
                        <td class="num">$ {total:,.2f}</td>
                    </tr>
                </table>
            </div>
            <div style="clear:both;"></div>
            <div class="footer">
                <p>Gracias por confiar en nosotros. Esta cotización es válida por 7 días a partir de la fecha de emisión.</p>
            </div>
        </body>
        </html>
        """

        doc = QTextDocument()
        doc.setHtml(html_doc)

        printer = QPrinter(QPrinter.PrinterMode.HighResolution)
        printer.setOutputFormat(QPrinter.OutputFormat.PdfFormat)
        printer.setOutputFileName(file_path)
        printer.setPageMargins(QMarginsF(15, 15, 15, 15), QPageLayout.Unit.Millimeter)

        try:
            doc.print(printer)
        except Exception as exc:
            QMessageBox.critical(self, "Error", f"No se pudo generar el PDF:\n{exc}")
            self._show_status("<small style='color:#c00'>Error al generar PDF.</small>")
            return

        QMessageBox.information(self, "Cotización generada", f"Se guardó la cotización en:\n{file_path}")
        self._show_status(
            "<small style='color:#0a7'>Cotización guardada en PDF.</small>"
        )

    def _show_status(self, html: str):
        self.lbl_status.setText(html)
        if html:
            QTimer.singleShot(2000, lambda: self.lbl_status.setText(""))

    def _refresh(self):
        prod = self.producto.currentText()
        qty = int(self.cantidad.value())
        p_unit = precio_unitario(prod, qty) if prod else 0.0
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
