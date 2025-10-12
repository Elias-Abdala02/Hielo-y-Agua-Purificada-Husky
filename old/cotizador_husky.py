import sys
import math
from PyQt6.QtWidgets import (
    QApplication, QWidget, QLabel, QComboBox, QSpinBox, QDoubleSpinBox,
    QCheckBox, QPushButton, QGridLayout, QLineEdit, QTextEdit,
    QDateEdit, QTimeEdit, QHBoxLayout, QVBoxLayout, QFrame, QToolButton
)
from PyQt6.QtCore import Qt, QDate, QTime, QPropertyAnimation

# --- Precios según el flier proporcionado ---
BOLSAS_TIERS = [
    (1, 5, 25.0),
    (6, 24, 22.0),
    (25, 49, 20.0),
    (50, 99, 18.0),
    (100, 10**9, 16.0),
]

BOLSON_TIERS = [
    (1, 5, 70.0),
    (6, 10, 63.0),
    (11, 19, 57.0),
    (20, 10**9, 52.0),
]

# Reglas de envío (del flier)
MIN_ENVIO_BOLSAS = 10
MIN_ENVIO_BOLSONES = 3
BASE_ENVIO = 20.0
KM_BASE = 3.0
COSTO_KM_ADICIONAL = 10.0

# Tamaño del paso para la hora (minutos)
TIME_STEP_MIN = 15

# Sidebar
SIDEBAR_EXPANDED = 240  # ancho en px cuando está abierto
ANIM_MS = 200


def precio_unitario(producto: str, cantidad: int) -> float:
    tiers = BOLSAS_TIERS if producto == "Bolsas 5 kg" else BOLSON_TIERS
    for low, high, price in tiers:
        if low <= cantidad <= high:
            return price
    return tiers[-1][2]


def elegible_envio(producto: str, cantidad: int) -> bool:
    return cantidad >= (MIN_ENVIO_BOLSAS if producto == "Bolsas 5 kg" else MIN_ENVIO_BOLSONES)


def costo_envio(dist_km: float) -> float:
    if dist_km <= 0:
        return 0.0
    if dist_km <= KM_BASE:
        return BASE_ENVIO
    extra_km = math.ceil(dist_km - KM_BASE)  # redondeo hacia arriba
    return BASE_ENVIO + extra_km * COSTO_KM_ADICIONAL


def detectar_url(texto: str) -> str | None:
    if not texto:
        return None
    for token in texto.split():
        t = token.strip()
        if t.lower().startswith(("http://", "https://")):
            return t
    return None


class Cotizador(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Cotizador • Hielo Husky")
        self.setMinimumWidth(820)
        self._build_ui()

    def _build_ui(self):
        # Layout raíz: sidebar (izq) + contenido principal (der)
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # --- Sidebar ---
        self.sidebar = QFrame()
        self.sidebar.setFrameShape(QFrame.Shape.NoFrame)
        self.sidebar.setStyleSheet("background:#f6f7f9;border-right:1px solid #e2e5ea;")
        self.sidebar.setMinimumWidth(0)
        self.sidebar.setMaximumWidth(0)  # inicia colapsada

        sb_layout = QVBoxLayout(self.sidebar)
        sb_layout.setContentsMargins(16, 16, 16, 16)
        sb_layout.setSpacing(10)

        sb_layout.addWidget(QLabel("<b>Menú</b>"))
        btns = [
            ("Nuevo pedido",),
            ("Historial (futuro)",),
            ("Clientes (futuro)",),
            ("Ajustes (futuro)",),
        ]
        for (text,) in btns:
            b = QPushButton(text)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setStyleSheet("padding:8px 10px;text-align:left;border-radius:10px;")
            b.setEnabled("(futuro)" not in text)
            sb_layout.addWidget(b)
        sb_layout.addStretch(1)

        root.addWidget(self.sidebar)

        # --- Contenido principal ---
        self.main = QWidget()
        root.addWidget(self.main, 1)  # se expande para ocupar el resto

        main_v = QVBoxLayout(self.main)
        main_v.setContentsMargins(16, 16, 16, 16)
        main_v.setSpacing(12)

        # Barra superior con botón hamburguesa + título
        topbar = QHBoxLayout()
        self.btn_toggle = QToolButton()
        self.btn_toggle.setText("☰")
        self.btn_toggle.setToolTip("Alternar barra lateral")
        self.btn_toggle.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_toggle.clicked.connect(self._toggle_sidebar)
        topbar.addWidget(self.btn_toggle, 0, Qt.AlignmentFlag.AlignLeft)

        title = QLabel("<h2 style='margin:0'>Hielo Husky — Cotizador</h2>")
        topbar.addWidget(title)
        topbar.addStretch(1)
        main_v.addLayout(topbar)

        # Grid con el formulario
        form = QWidget()
        layout = QGridLayout(form)
        layout.setHorizontalSpacing(12)
        layout.setVerticalSpacing(8)
        row = 0

        subtitle = QLabel("<div style='color:#555'>Bolsas 5 kg y Bolsones</div>")
        layout.addWidget(subtitle, row, 0, 1, 4)
        row += 1

        # ===== Datos del pedido =====
        layout.addWidget(QLabel("Cliente"), row, 0)
        self.cliente = QLineEdit()
        self.cliente.setPlaceholderText("Nombre del cliente")
        layout.addWidget(self.cliente, row, 1, 1, 3)
        row += 1

        # Fecha y hora separadas
        layout.addWidget(QLabel("Fecha"), row, 0)
        self.fecha_entrega = QDateEdit()
        self.fecha_entrega.setCalendarPopup(True)
        self.fecha_entrega.setDate(QDate.currentDate())
        layout.addWidget(self.fecha_entrega, row, 1)

        layout.addWidget(QLabel("Hora"), row, 2)
        self.hora_entrega = QTimeEdit()
        self.hora_entrega.setTime(QTime.currentTime())
        self.hora_entrega.setDisplayFormat("HH:mm")
        # Guarda el último valor en minutos y conecta el “snap”
        self._last_minutes = self._total_minutes(self.hora_entrega.time())
        self.hora_entrega.timeChanged.connect(self._snap_time_step)
        layout.addWidget(self.hora_entrega, row, 3)
        row += 1

        layout.addWidget(QLabel("Dirección / Link"), row, 0)
        self.direccion = QTextEdit()
        self.direccion.setPlaceholderText("Pega la dirección tal cual te la mandan o un link de Google Maps/Waze")
        self.direccion.textChanged.connect(self._on_direccion_changed)
        layout.addWidget(self.direccion, row, 1, 1, 3)
        row += 1

        self.lbl_dir_status = QLabel("<small style='color:#666'>Ingresar dirección o link…</small>")
        layout.addWidget(self.lbl_dir_status, row, 0, 1, 4)
        row += 1

        # ===== Productos y envío =====
        layout.addWidget(QLabel("Producto"), row, 0)
        self.producto = QComboBox()
        self.producto.addItems(["Bolsas 5 kg", "Bolsones"])
        self.producto.currentIndexChanged.connect(self._refresh)
        layout.addWidget(self.producto, row, 1)

        layout.addWidget(QLabel("Cantidad"), row, 2)
        self.cantidad = QSpinBox()
        self.cantidad.setRange(1, 100000)
        self.cantidad.setValue(10)
        self.cantidad.valueChanged.connect(self._refresh)
        layout.addWidget(self.cantidad, row, 3)
        row += 1

        layout.addWidget(QLabel("Distancia (km)"), row, 0)
        self.km = QDoubleSpinBox()
        self.km.setRange(0.0, 10000.0)
        self.km.setDecimals(2)
        self.km.setSingleStep(0.5)
        self.km.setValue(0.0)
        self.km.valueChanged.connect(self._refresh)
        layout.addWidget(self.km, row, 1)

        self.chk_envio = QCheckBox("Solicitar envío a domicilio")
        self.chk_envio.stateChanged.connect(self._refresh)
        layout.addWidget(self.chk_envio, row, 2, 1, 2)
        row += 1

        # ===== Totales =====
        self.out_unitario = self._add_output_row(layout, row, "Precio unitario ($)")
        row += 1
        self.out_subtotal = self._add_output_row(layout, row, "Subtotal ($)")
        row += 1
        self.out_envio = self._add_output_row(layout, row, "Envío ($)")
        row += 1
        self.out_total = self._add_output_row(layout, row, "Total ($)")
        row += 1

        # ===== Acciones =====
        self.btn_clear = QPushButton("Limpiar")
        self.btn_clear.clicked.connect(self._limpiar)
        layout.addWidget(self.btn_clear, row, 2, 1, 2)
        row += 1

        # Nota de reglas
        nota = (
            "<small style='color:#666'>Reglas de envío: desde 10 bolsas o 3 bolsones. "
            "$20 hasta 3 km, +$10 por km adicional (redondeo hacia arriba). "
            "Si no cumple mínimo de envío, el checkbox se desactiva. "
            "Si la dirección contiene un link válido (http/https), en el futuro se generará un QR para el PDF.</small>"
        )
        layout.addWidget(QLabel(nota), row, 0, 1, 4, alignment=Qt.AlignmentFlag.AlignLeft)

        main_v.addWidget(form)
        
        self._refresh()

    # --- Sidebar toggle ---
    def _toggle_sidebar(self):
        current = self.sidebar.maximumWidth()
        target = SIDEBAR_EXPANDED if current == 0 else 0
        anim = QPropertyAnimation(self.sidebar, b"maximumWidth", self)
        anim.setDuration(ANIM_MS)
        anim.setStartValue(current)
        anim.setEndValue(target)
        anim.start()
        # Guardar en atributo para evitar GC
        self._anim = anim

    def _add_output_row(self, layout: QGridLayout, row: int, label: str) -> QLineEdit:
        layout.addWidget(QLabel(label), row, 0)
        field = QLineEdit()
        field.setAlignment(Qt.AlignmentFlag.AlignRight)
        field.setReadOnly(True)
        layout.addWidget(field, row, 1, 1, 3)
        return field

    def _on_direccion_changed(self):
        texto = self.direccion.toPlainText().strip()
        url = detectar_url(texto)
        if url:
            self.lbl_dir_status.setText(
                f"<small style='color:#0a7'>Link detectado ✓ → <code>{url}</code> (se podrá generar QR)</small>"
            )
        else:
            self.lbl_dir_status.setText(
                "<small style='color:#666'>Dirección libre (sin link). Puedes pegar URL de Google Maps o Waze.</small>"
            )

    # --- Utilidades de hora ---
    def _total_minutes(self, t: QTime) -> int:
        return t.hour() * 60 + t.minute()

    def _snap_time_step(self, t: QTime):
        """
        Ajusta a múltiplos de TIME_STEP_MIN respetando la dirección (↑/↓),
        para que ambas flechas funcionen correctamente.
        """
        new_total = self._total_minutes(t)
        old_total = getattr(self, "_last_minutes", new_total)

        # diferencia mínima con wrap de 24h (−720..+719)
        diff = (new_total - old_total + 720) % (24 * 60) - 720

        step = TIME_STEP_MIN
        if diff >= 0:
            # moviste hacia arriba → ceil
            snapped = ((new_total + step - 1) // step) * step
        else:
            # moviste hacia abajo → floor
            snapped = (new_total // step) * step

        snapped %= (24 * 60)

        if snapped != new_total:
            h, m = divmod(snapped, 60)
            self.hora_entrega.blockSignals(True)
            self.hora_entrega.setTime(QTime(h, m))
            self.hora_entrega.blockSignals(False)
            new_total = snapped

        self._last_minutes = new_total

    # --- Acciones ---
    def _limpiar(self):
        self.cliente.clear()
        self.fecha_entrega.setDate(QDate.currentDate())
        now = QTime.currentTime()
        self.hora_entrega.setTime(now)
        self._last_minutes = self._total_minutes(now)  # importante para el snap
        self.direccion.clear()
        self.producto.setCurrentIndex(0)
        self.cantidad.setValue(10)
        self.km.setValue(0.0)
        self.chk_envio.setChecked(False)
        self._refresh()

    def _refresh(self):
        prod = self.producto.currentText()
        qty = int(self.cantidad.value())
        dist = float(self.km.value())

        p_unit = precio_unitario(prod, qty)
        subtotal = p_unit * qty

        elegible = elegible_envio(prod, qty)
        self.chk_envio.setEnabled(elegible)
        if not elegible:
            self.chk_envio.setChecked(False)

        envio = costo_envio(dist) if self.chk_envio.isChecked() else 0.0
        total = subtotal + envio

        self.out_unitario.setText(f"{p_unit:,.2f}")
        self.out_subtotal.setText(f"{subtotal:,.2f}")
        self.out_envio.setText(f"{envio:,.2f}")
        self.out_total.setText(f"{total:,.2f}")


if __name__ == "__main__":
    app = QApplication(sys.argv)
    w = Cotizador()
    w.show()
    sys.exit(app.exec())

