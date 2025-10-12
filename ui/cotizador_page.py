from PyQt6.QtWidgets import (
    QApplication,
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
)
from PyQt6.QtCore import Qt, QDate, QTime, QTimer

from core.pricing import precio_unitario, elegible_envio, costo_envio, TIME_STEP_MIN, get_products
from core.utils import detectar_url
from .widgets import make_output_row


class CotizadorPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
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
        self.btn_copy = QPushButton("Copiar cotización")
        self.btn_copy.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_copy.clicked.connect(self._copy_quote)
        actions.addWidget(self.btn_copy)
        self.btn_clear = QPushButton("Limpiar")
        self.btn_clear.clicked.connect(self._limpiar)
        actions.addWidget(self.btn_clear)
        actions.addStretch(1)
        grid.addLayout(actions, row, 0, 1, 4)
        row += 1

        self.lbl_copy_status = QLabel("")
        grid.addWidget(self.lbl_copy_status, row, 0, 1, 4)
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
        self._refresh()
        self._show_copy_status("")

    def _copy_quote(self):
        prod = self.producto.currentText()
        qty = int(self.cantidad.value())
        dist = float(self.km.value())
        p_unit = precio_unitario(prod, qty)
        subtotal = p_unit * qty
        envio_ok = self.chk_envio.isChecked()
        envio_cost = costo_envio(dist) if envio_ok else 0.0
        total = subtotal + envio_cost

        cliente = (self.cliente.text() or "").strip()
        fecha = self.fecha_entrega.date().toString("yyyy-MM-dd")
        hora = self.hora_entrega.time().toString("HH:mm")
        direccion = (self.direccion.toPlainText() or "").strip()
        url = detectar_url(direccion)

        lines = []
        if cliente:
            lines.append(f"Cliente: {cliente}")
        lines.append(f"Entrega: {fecha} {hora}")
        if direccion:
            lines.append(("Dirección/Link: " if url else "Dirección: ") + direccion)
        lines += [
            "",
            f"Producto: {prod}",
            f"Cantidad: {qty}",
            f"Distancia: {dist:.2f} km",
            f"Precio unitario: ${p_unit:,.2f}",
            f"Subtotal: ${subtotal:,.2f}",
            f"Envío: ${envio_cost:,.2f}" if envio_ok else "Envío: N/A",
            f"TOTAL: ${total:,.2f}",
        ]
        QApplication.clipboard().setText("\n".join(lines))
        self._show_copy_status(
            "<small style='color:#0a7'>Copiado ✓ Listo para pegar en WhatsApp</small>"
        )

    def _show_copy_status(self, html: str):
        self.lbl_copy_status.setText(html)
        if html:
            QTimer.singleShot(2000, lambda: self.lbl_copy_status.setText(""))

    def _refresh(self):
        prod = self.producto.currentText()
        qty = int(self.cantidad.value())
        dist = float(self.km.value())
        p_unit = precio_unitario(prod, qty)
        subtotal = p_unit * qty
        elig = elegible_envio(prod, qty)
        self.chk_envio.setEnabled(elig)
        if not elig:
            self.chk_envio.setChecked(False)
        envio = costo_envio(dist) if self.chk_envio.isChecked() else 0.0
        total = subtotal + envio
        self.out_unitario.setText(f"{p_unit:,.2f}")
        self.out_subtotal.setText(f"{subtotal:,.2f}")
        self.out_envio.setText(f"{envio:,.2f}")
        self.out_total.setText(f"{total:,.2f}")
