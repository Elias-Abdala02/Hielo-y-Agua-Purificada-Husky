from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List

from PyQt6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QCalendarWidget,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
)
from PyQt6.QtCore import Qt, QDate
from PyQt6.QtGui import QTextCharFormat, QColor

from core.records import get_sales


class CalendarPage(QWidget):
    """Calendario / agenda de entregas basado en el historial de ventas."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.sales_by_date: Dict[QDate, List[Dict[str, Any]]] = {}
        self._highlighted_dates: Dict[QDate, QTextCharFormat] = {}
        self._build_ui()
        self._refresh_data()

    # ------------------------------------------------------------------ UI
    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        header = QHBoxLayout()
        title = QLabel("Calendario de entregas")
        title.setStyleSheet("font-size:18px;font-weight:bold;color:#333")
        header.addWidget(title)
        header.addStretch(1)
        layout.addLayout(header)

        self.calendar = QCalendarWidget()
        self.calendar.setGridVisible(True)
        self.calendar.selectionChanged.connect(self._on_date_selected)
        layout.addWidget(self.calendar)

        self.lbl_summary = QLabel("Selecciona un día en el calendario para ver las entregas programadas.")
        self.lbl_summary.setStyleSheet("color:#444;")
        layout.addWidget(self.lbl_summary)

        self.tbl_events = QTableWidget(0, 6)
        self.tbl_events.setHorizontalHeaderLabels(
            ["Hora", "Cliente", "Teléfono", "Estado", "Dirección/Zona", "Total ($)"]
        )
        header_view = self.tbl_events.horizontalHeader()
        header_view.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header_view.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header_view.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header_view.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        header_view.setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        header_view.setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)
        self.tbl_events.verticalHeader().setVisible(False)
        self.tbl_events.setAlternatingRowColors(True)
        self.tbl_events.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        layout.addWidget(self.tbl_events, 1)

    # ----------------------------------------------------------------- data helpers
    def _refresh_data(self) -> None:
        self.sales_by_date.clear()
        history = get_sales()
        for sale in history:
            date_str = sale.get("delivery_date")
            if not date_str:
                continue
            qdate = QDate.fromString(str(date_str), "yyyy-MM-dd")
            if not qdate.isValid():
                continue
            self.sales_by_date.setdefault(qdate, []).append(sale)
        self._refresh_calendar_formats()
        self._on_date_selected()

    def _refresh_calendar_formats(self) -> None:
        # Reset previous highlights
        default_format = QTextCharFormat()
        for date in list(self._highlighted_dates.keys()):
            self.calendar.setDateTextFormat(date, default_format)
        self._highlighted_dates.clear()

        today = QDate.currentDate()
        future_format = QTextCharFormat()
        future_format.setBackground(QColor("#c8f7c5"))
        future_format.setForeground(Qt.GlobalColor.black)

        past_format = QTextCharFormat()
        past_format.setBackground(QColor("#e0e0e0"))
        past_format.setForeground(Qt.GlobalColor.black)

        for qdate, records in self.sales_by_date.items():
            fmt = future_format if qdate >= today else past_format
            self.calendar.setDateTextFormat(qdate, fmt)
            self._highlighted_dates[qdate] = fmt

    def _on_date_selected(self) -> None:
        date = self.calendar.selectedDate()
        records = list(self.sales_by_date.get(date, []))
        display_date = date.toString("dddd dd 'de' MMMM yyyy")
        self.tbl_events.setRowCount(0)

        if not records:
            self.lbl_summary.setText(f"No hay entregas registradas para {display_date}.")
            return

        now = datetime.now()
        rows = []
        total_amount = 0.0
        for sale in records:
            try:
                time_str = (sale.get("delivery_time") or "").strip() or "00:00"
                status = "Pendiente"
                try:
                    dt = datetime.strptime(f"{sale.get('delivery_date')} {time_str}", "%Y-%m-%d %H:%M")
                    if dt < now:
                        status = "Entregado"
                except Exception:
                    status = "Entregado" if date < QDate.currentDate() else "Pendiente"

                try:
                    total_val = float(sale.get("total", 0.0))
                except (TypeError, ValueError):
                    total_val = 0.0

                phone = self._normalize_phone(sale.get("client_phone"))
                rows.append(
                    [
                        time_str,
                        sale.get("client") or "Sin cliente",
                        phone,
                        status,
                        sale.get("address") or sale.get("colonia") or "",
                        f"{total_val:.2f}",
                    ]
                )
                total_amount += total_val
            except Exception:
                continue

        self.tbl_events.setRowCount(len(rows))
        for r, data in enumerate(rows):
            for c, value in enumerate(data):
                item = QTableWidgetItem(str(value))
                if c in (0, 2, 3, 5):
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.tbl_events.setItem(r, c, item)

        self.lbl_summary.setText(
            f"{len(rows)} entrega(s) programadas para {display_date}. "
            f"Total estimado: $ {total_amount:,.2f}"
        )

    # ----------------------------------------------------------------- public API
    def refresh(self) -> None:
        self._refresh_data()

    def on_sale_saved(self, sale: Dict[str, Any]) -> None:
        self._refresh_data()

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
