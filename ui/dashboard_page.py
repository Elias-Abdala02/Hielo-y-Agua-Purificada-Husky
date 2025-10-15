from __future__ import annotations

from PyQt6.QtCore import Qt, QSize
from PyQt6.QtGui import QColor, QPainter, QPen, QFont
from PyQt6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QGroupBox,
    QLabel,
    QTableWidget,
    QTableWidgetItem,
)

from core.metrics import compute_dashboard_metrics


class LineChartWidget(QWidget):
    """Simple line chart for evolution metrics."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._data: list[tuple[str, float]] = []
        self.setMinimumHeight(180)
        self.setAutoFillBackground(True)

    def set_data(self, points: list[tuple[str, float]]) -> None:
        self._data = points
        self.update()

    def sizeHint(self) -> QSize:
        return QSize(320, 200)

    def paintEvent(self, event) -> None:  # type: ignore[override]
        painter = QPainter(self)
        rect = self.rect()
        painter.fillRect(rect, QColor("#f8f9fb"))
        painter.setRenderHints(QPainter.RenderHint.Antialiasing, True)

        if not self._data:
            painter.setPen(QPen(QColor("#888"), 1))
            painter.setFont(QFont("Arial", 10))
            painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, "Sin datos suficientes")
            painter.end()
            return

        left = rect.left() + 40
        right = rect.right() - 20
        top = rect.top() + 20
        bottom = rect.bottom() - 30

        values = [v for _, v in self._data]
        max_val = max(values) if values else 0.0
        min_val = min(values) if values else 0.0
        if max_val == min_val:
            max_val = min_val + 1.0

        count = len(self._data)
        step_x = (right - left) / max(1, count - 1)

        points = []
        for idx, (_, value) in enumerate(self._data):
            x = left + idx * step_x
            norm = (value - min_val) / (max_val - min_val)
            y = bottom - norm * (bottom - top)
            points.append((x, y, value))

        # axes
        painter.setPen(QPen(QColor("#bbb"), 1))
        painter.drawLine(left, bottom, right, bottom)
        painter.drawLine(left, top, left, bottom)

        # line
        pen = QPen(QColor("#2b6cb0"), 2)
        painter.setPen(pen)
        for idx in range(1, len(points)):
            x1, y1, _ = points[idx - 1]
            x2, y2, _ = points[idx]
            painter.drawLine(int(x1), int(y1), int(x2), int(y2))

        # markers
        painter.setBrush(QColor("#2b6cb0"))
        for x, y, _ in points:
            painter.drawEllipse(int(x) - 3, int(y) - 3, 6, 6)

        # labels
        painter.setFont(QFont("Arial", 8))
        painter.setPen(QPen(QColor("#666"), 1))
        painter.drawText(left - 35, top + 10, f"{max_val:,.0f}")
        painter.drawText(left - 35, bottom, f"{min_val:,.0f}")

        painter.end()


class DashboardPage(QWidget):
    """Pestaña con métricas y visualizaciones generales."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        layout.addWidget(self._build_sales_group())
        layout.addWidget(self._build_deliveries_group())
        layout.addWidget(self._build_clients_group())
        layout.addWidget(self._build_finance_group())
        layout.addWidget(self._build_logistics_group())
        layout.addStretch(1)

    # ----------------------------- groups ---------------------------------
    def _build_sales_group(self) -> QWidget:
        group = QGroupBox("Ventas")
        grid = QGridLayout(group)
        grid.setContentsMargins(12, 12, 12, 12)
        grid.setHorizontalSpacing(18)
        grid.setVerticalSpacing(8)

        self.lbl_sales_day = QLabel("$ 0.00")
        self.lbl_sales_week = QLabel("$ 0.00")
        self.lbl_sales_month = QLabel("$ 0.00")
        self.lbl_sales_avg_client = QLabel("$ 0.00")
        self.lbl_top_product = QLabel("—")

        for lbl in (
            self.lbl_sales_day,
            self.lbl_sales_week,
            self.lbl_sales_month,
            self.lbl_sales_avg_client,
            self.lbl_top_product,
        ):
            lbl.setStyleSheet("font-weight:bold;color:#1a365d;")

        grid.addWidget(QLabel("Ventas del día"), 0, 0, Qt.AlignmentFlag.AlignLeft)
        grid.addWidget(self.lbl_sales_day, 0, 1)
        grid.addWidget(QLabel("Ventas de la semana"), 1, 0)
        grid.addWidget(self.lbl_sales_week, 1, 1)
        grid.addWidget(QLabel("Ventas del mes"), 2, 0)
        grid.addWidget(self.lbl_sales_month, 2, 1)
        grid.addWidget(QLabel("Promedio por cliente"), 3, 0)
        grid.addWidget(self.lbl_sales_avg_client, 3, 1)
        grid.addWidget(QLabel("Producto más vendido"), 4, 0)
        grid.addWidget(self.lbl_top_product, 4, 1)

        self.chart = LineChartWidget()
        grid.addWidget(QLabel("Evolución (últimos días)"), 0, 2, 1, 1, Qt.AlignmentFlag.AlignLeft)
        grid.addWidget(self.chart, 1, 2, 4, 1)

        # Ventas por zona
        self.tbl_zones = QTableWidget(0, 2)
        self.tbl_zones.setHorizontalHeaderLabels(["Zona / Colonia", "Total ($)"])
        self.tbl_zones.horizontalHeader().setStretchLastSection(True)
        self.tbl_zones.verticalHeader().setVisible(False)
        self.tbl_zones.setAlternatingRowColors(True)
        self.tbl_zones.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tbl_zones.setMinimumHeight(260)
        grid.addWidget(QLabel("Ventas por zona (top 10)"), 5, 0, 1, 2)
        grid.addWidget(self.tbl_zones, 6, 0, 1, 3)

        return group

    def _build_deliveries_group(self) -> QWidget:
        group = QGroupBox("Entregas")
        grid = QGridLayout(group)
        grid.setContentsMargins(12, 12, 12, 12)
        grid.setHorizontalSpacing(18)
        grid.setVerticalSpacing(8)

        self.lbl_delivered = QLabel("0")
        self.lbl_pending = QLabel("0")
        self.lbl_cancelled = QLabel("0")
        self.lbl_avg_distance = QLabel("0 km")

        for lbl in (self.lbl_delivered, self.lbl_pending, self.lbl_cancelled, self.lbl_avg_distance):
            lbl.setStyleSheet("font-weight:bold;color:#1a365d;")

        grid.addWidget(QLabel("Pedidos entregados"), 0, 0)
        grid.addWidget(self.lbl_delivered, 0, 1)
        grid.addWidget(QLabel("Pedidos pendientes"), 1, 0)
        grid.addWidget(self.lbl_pending, 1, 1)
        grid.addWidget(QLabel("Pedidos cancelados"), 2, 0)
        grid.addWidget(self.lbl_cancelled, 2, 1)
        grid.addWidget(QLabel("Distancia promedio por pedido"), 3, 0)
        grid.addWidget(self.lbl_avg_distance, 3, 1)

        return group

    def _build_clients_group(self) -> QWidget:
        group = QGroupBox("Clientes")
        grid = QGridLayout(group)
        grid.setContentsMargins(12, 12, 12, 12)
        grid.setHorizontalSpacing(18)
        grid.setVerticalSpacing(8)

        self.lbl_new_clients = QLabel("0")
        self.lbl_freq_week = QLabel("0")
        self.lbl_freq_month = QLabel("0")
        self.lbl_favor_clients = QLabel("0")

        for lbl in (self.lbl_new_clients, self.lbl_freq_week, self.lbl_freq_month, self.lbl_favor_clients):
            lbl.setStyleSheet("font-weight:bold;color:#1a365d;")

        grid.addWidget(QLabel("Nuevos clientes del mes"), 0, 0)
        grid.addWidget(self.lbl_new_clients, 0, 1)
        grid.addWidget(QLabel("Clientes frecuentes (7 días)"), 1, 0)
        grid.addWidget(self.lbl_freq_week, 1, 1)
        grid.addWidget(QLabel("Clientes frecuentes (30 días)"), 2, 0)
        grid.addWidget(self.lbl_freq_month, 2, 1)
        grid.addWidget(QLabel("Clientes con hielo a favor"), 3, 0)
        grid.addWidget(self.lbl_favor_clients, 3, 1)

        self.lbl_favor_note = QLabel("<small style='color:#666'>Seguimiento de bolsas pendiente de implementación.</small>")
        grid.addWidget(self.lbl_favor_note, 4, 0, 1, 2)

        return group

    def _build_finance_group(self) -> QWidget:
        group = QGroupBox("Ingresos y costos")
        grid = QGridLayout(group)
        grid.setContentsMargins(12, 12, 12, 12)
        grid.setHorizontalSpacing(18)
        grid.setVerticalSpacing(8)

        self.lbl_income_period = QLabel("$ 0.00")
        self.lbl_costs_period = QLabel("$ 0.00")
        self.lbl_margin = QLabel("0 %")
        self.lbl_income_total = QLabel("$ 0.00")

        for lbl in (self.lbl_income_period, self.lbl_costs_period, self.lbl_margin, self.lbl_income_total):
            lbl.setStyleSheet("font-weight:bold;color:#1a365d;")

        grid.addWidget(QLabel("Ingresos del mes"), 0, 0)
        grid.addWidget(self.lbl_income_period, 0, 1)
        grid.addWidget(QLabel("Costo estimado (mes)"), 1, 0)
        grid.addWidget(self.lbl_costs_period, 1, 1)
        grid.addWidget(QLabel("Margen promedio"), 2, 0)
        grid.addWidget(self.lbl_margin, 2, 1)
        grid.addWidget(QLabel("Ingresos acumulados"), 3, 0)
        grid.addWidget(self.lbl_income_total, 3, 1)

        return group

    def _build_logistics_group(self) -> QWidget:
        group = QGroupBox("Logística y eficiencia")
        grid = QGridLayout(group)
        grid.setContentsMargins(12, 12, 12, 12)
        grid.setHorizontalSpacing(18)
        grid.setVerticalSpacing(8)

        self.lbl_km_avg = QLabel("0 km")
        self.lbl_shipping_avg = QLabel("$ 0.00")
        self.lbl_driver_info = QLabel("No disponible en los datos actuales")

        for lbl in (self.lbl_km_avg, self.lbl_shipping_avg):
            lbl.setStyleSheet("font-weight:bold;color:#1a365d;")

        grid.addWidget(QLabel("Kilómetros promedio por entrega"), 0, 0)
        grid.addWidget(self.lbl_km_avg, 0, 1)
        grid.addWidget(QLabel("Costo promedio de envío"), 1, 0)
        grid.addWidget(self.lbl_shipping_avg, 1, 1)
        grid.addWidget(QLabel("Entregas por conductor/vehículo"), 2, 0)
        grid.addWidget(self.lbl_driver_info, 2, 1)

        return group

    # ----------------------------- refresh --------------------------------
    def refresh(self) -> None:
        metrics = compute_dashboard_metrics()
        ventas = metrics["ventas"]
        entregas = metrics["entregas"]
        clientes = metrics["clientes"]
        finanzas = metrics["finanzas"]
        logistica = metrics["logistica"]

        self.lbl_sales_day.setText(self._format_currency(ventas["total_dia"]))
        self.lbl_sales_week.setText(self._format_currency(ventas["total_semana"]))
        self.lbl_sales_month.setText(self._format_currency(ventas["total_mes"]))
        self.lbl_sales_avg_client.setText(self._format_currency(ventas["promedio_cliente"]))
        self.lbl_top_product.setText(ventas["producto_top"] or "Sin datos")

        self._populate_zones_table(ventas["zona_totales"])
        self.chart.set_data(ventas["evolucion"])

        self.lbl_delivered.setText(str(entregas["entregadas"]))
        self.lbl_pending.setText(str(entregas["pendientes"]))
        self.lbl_cancelled.setText(str(entregas["canceladas"]))
        self.lbl_avg_distance.setText(self._format_distance(entregas["distancia_promedio"]))

        self.lbl_new_clients.setText(str(clientes["nuevos_mes"]))
        self.lbl_freq_week.setText(str(clientes["frecuentes_semana"]))
        self.lbl_freq_month.setText(str(clientes["frecuentes_mes"]))
        self.lbl_favor_clients.setText(str(clientes["favor_count"]))

        self.lbl_income_period.setText(self._format_currency(finanzas["ingresos_periodo"]))
        self.lbl_costs_period.setText(self._format_currency(finanzas["costos_periodo"]))
        self.lbl_margin.setText(f"{finanzas['margen_pct']:.1f} %")
        self.lbl_income_total.setText(self._format_currency(finanzas["ingresos_totales"]))

        self.lbl_km_avg.setText(self._format_distance(logistica["km_promedio"]))
        self.lbl_shipping_avg.setText(self._format_currency(logistica["envio_promedio"]))
        self.lbl_driver_info.setText(str(logistica["entregas_por_conductor"]))

    def _populate_zones_table(self, rows: list[tuple[str, float]]) -> None:
        self.tbl_zones.setRowCount(len(rows))
        for r, (zone, total) in enumerate(rows):
            zone_item = QTableWidgetItem(zone or "Sin zona")
            total_item = QTableWidgetItem(self._format_currency(total))
            total_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.tbl_zones.setItem(r, 0, zone_item)
            self.tbl_zones.setItem(r, 1, total_item)

    @staticmethod
    def _format_currency(value: float | None) -> str:
        return f"$ {value:,.2f}" if value is not None else "$ 0.00"

    @staticmethod
    def _format_distance(value: float | None) -> str:
        return f"{value:.1f} km" if value is not None else "0 km"
