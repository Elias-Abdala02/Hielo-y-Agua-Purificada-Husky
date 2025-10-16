from __future__ import annotations

from typing import Dict, Any, List

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QComboBox,
    QSpinBox,
    QPushButton,
    QMessageBox,
)

from core.records import get_clients
from core.favor import get_balances, get_client_balance, update_balance


class FavorPage(QWidget):
    """Administración de clientes con hielo a favor."""

    balance_changed = pyqtSignal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._clients: List[Dict[str, Any]] = []
        self._balances: Dict[str, Dict[str, Dict[str, Any]]] = {}
        self._product_keys: List[str] = []
        self._build_ui()
        self.reload_data()

    # ------------------------------------------------------------------ UI
    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        self.tbl_balances = QTableWidget(0, 1)
        self.tbl_balances.setHorizontalHeaderLabels(["Cliente"])
        header = self.tbl_balances.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.tbl_balances.verticalHeader().setVisible(False)
        self.tbl_balances.setAlternatingRowColors(True)
        self.tbl_balances.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tbl_balances.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tbl_balances.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.tbl_balances.itemSelectionChanged.connect(self._on_table_selection)
        layout.addWidget(self.tbl_balances, 1)

        controls = QHBoxLayout()
        controls.setSpacing(12)

        controls.addWidget(QLabel("Cliente"))
        self.cb_client = QComboBox()
        self.cb_client.currentIndexChanged.connect(self._on_client_changed)
        controls.addWidget(self.cb_client, 1)

        controls.addWidget(QLabel("Producto"))
        self.cb_product = QComboBox()
        self.cb_product.currentIndexChanged.connect(self._on_product_changed)
        controls.addWidget(self.cb_product, 1)

        controls.addWidget(QLabel("Entregar"))
        self.sp_quantity = QSpinBox()
        self.sp_quantity.setRange(1, 1_000_000)
        controls.addWidget(self.sp_quantity)

        self.btn_deliver = QPushButton("Registrar entrega")
        self.btn_deliver.clicked.connect(self._deliver_stock)
        controls.addWidget(self.btn_deliver)

        controls.addStretch(1)
        layout.addLayout(controls)

        self.lbl_status = QLabel("")
        layout.addWidget(self.lbl_status)

    # ---------------------------------------------------------------- data helpers
    def reload_data(self) -> None:
        self._clients = get_clients()
        self._balances = get_balances()

        clients_with_flag = []
        for client in self._clients:
            cid = client.get("id")
            if not cid:
                continue
            if client.get("permitido_favor"):
                clients_with_flag.append(client)
            else:
                entries = self._balances.get(cid, {})
                if any((info or {}).get("quantity", 0) > 0 for info in entries.values()):
                    clients_with_flag.append(client)

        # Ensure balances also include clients not in list
        existing_ids = {c.get("id") for c in clients_with_flag}
        for cid, products in self._balances.items():
            if cid not in existing_ids and any((info or {}).get("quantity", 0) > 0 for info in products.values()):
                clients_with_flag.append({"id": cid, "nombre": f"Cliente {cid}", "permitido_favor": True})

        self._clients_with_favor = sorted(clients_with_flag, key=lambda c: (c.get("nombre") or c.get("razon_social") or "").lower())

        product_keys = set()
        for client in self._clients_with_favor:
            cid = client.get("id")
            if not cid:
                continue
            for product_id, info in self._balances.get(cid, {}).items():
                if (info or {}).get("quantity", 0) > 0:
                    product_keys.add(product_id)
        self._product_keys = sorted(product_keys)
        self._product_labels = {}
        for key in self._product_keys:
            label = None
            for client in self._clients_with_favor:
                cid = client.get("id")
                info = self._balances.get(cid, {}).get(key)
                if info and isinstance(info, dict):
                    label = info.get("meta", {}).get("product_name")
                    if label:
                        break
            self._product_labels[key] = label or key

        self._reload_table()
        self._reload_client_combo()
        self._set_status("Listo.")

    def _reload_table(self) -> None:
        columns = ["Cliente"] + [self._product_labels.get(key, key) for key in self._product_keys]
        self.tbl_balances.setColumnCount(len(columns))
        self.tbl_balances.setHorizontalHeaderLabels(columns)

        header = self.tbl_balances.horizontalHeader()
        for idx in range(len(columns)):
            if idx == 0:
                header.setSectionResizeMode(idx, QHeaderView.ResizeMode.Stretch)
            else:
                header.setSectionResizeMode(idx, QHeaderView.ResizeMode.ResizeToContents)

        self.tbl_balances.setRowCount(len(self._clients_with_favor))
        for row, client in enumerate(self._clients_with_favor):
            cid = client.get("id")
            display_name = client.get("nombre") or client.get("razon_social") or client.get("alias") or cid or "Cliente"
            item = QTableWidgetItem(display_name)
            item.setData(Qt.ItemDataRole.UserRole, cid)
            self.tbl_balances.setItem(row, 0, item)

            balances = self._balances.get(cid, {})
            for col, product_key in enumerate(self._product_keys, start=1):
                quantity = (balances.get(product_key) or {}).get("quantity", 0)
                cell = QTableWidgetItem(f"{quantity:.0f}")
                cell.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.tbl_balances.setItem(row, col, cell)

    def _reload_client_combo(self) -> None:
        self.cb_client.blockSignals(True)
        self.cb_client.clear()
        for client in self._clients_with_favor:
            cid = client.get("id")
            name = client.get("nombre") or client.get("razon_social") or client.get("alias") or cid or "Cliente"
            self.cb_client.addItem(name, cid)
        self.cb_client.blockSignals(False)
        if self.cb_client.count() > 0:
            self.cb_client.setCurrentIndex(0)
            self._on_client_changed(self.cb_client.currentIndex())
        else:
            self.cb_product.clear()
            self.sp_quantity.setEnabled(False)
            self.btn_deliver.setEnabled(False)

    # -------------------------------------------------------------- interactions
    def _on_table_selection(self) -> None:
        selected = self.tbl_balances.currentItem()
        if not selected:
            return
        cid = selected.data(Qt.ItemDataRole.UserRole)
        index = self.cb_client.findData(cid)
        if index != -1:
            self.cb_client.setCurrentIndex(index)

    def _on_client_changed(self, index: int) -> None:
        cid = self.cb_client.itemData(index)
        self._reload_products_combo(cid)

    def _reload_products_combo(self, client_id: str | None) -> None:
        self.cb_product.blockSignals(True)
        self.cb_product.clear()
        balances = get_client_balance(client_id) if client_id else {}
        positive = [(pid, info) for pid, info in balances.items() if (info or {}).get("quantity", 0) > 0]
        for pid, info in positive:
            label = info.get("meta", {}).get("product_name") if isinstance(info, dict) else None
            if not label:
                label = self._product_labels.get(pid, pid)
            self.cb_product.addItem(str(label), pid)
        self.cb_product.blockSignals(False)
        has_products = self.cb_product.count() > 0
        self.btn_deliver.setEnabled(has_products)
        self.sp_quantity.setEnabled(has_products)
        if has_products:
            self.cb_product.setCurrentIndex(0)
            self._on_product_changed(self.cb_product.currentIndex())
        else:
            self.sp_quantity.setValue(1)
            self.sp_quantity.setMaximum(1)

    def _on_product_changed(self, index: int) -> None:
        cid = self.cb_client.currentData()
        pid = self.cb_product.itemData(index)
        if not cid or not pid:
            return
        balance = get_client_balance(cid).get(pid, {})
        available = int((balance or {}).get("quantity", 0))
        self.sp_quantity.setMaximum(max(1, available))
        self.sp_quantity.setValue(min(self.sp_quantity.value(), max(1, available)))
        if available <= 0:
            self.btn_deliver.setEnabled(False)
        else:
            self.btn_deliver.setEnabled(True)

    def _deliver_stock(self) -> None:
        cid = self.cb_client.currentData()
        pid = self.cb_product.currentData()
        amount = self.sp_quantity.value()
        if not cid or not pid:
            QMessageBox.warning(self, "Selecciona cliente", "Debes elegir un cliente y un producto.")
            return
        balance = get_client_balance(cid).get(pid, {})
        available = float((balance or {}).get("quantity", 0))
        if available <= 0:
            QMessageBox.warning(self, "Sin stock", "El cliente no tiene saldo disponible de este producto.")
            return
        if amount > available:
            QMessageBox.warning(self, "Excede saldo", f"No puedes entregar {amount}; solo hay {available:.0f} en saldo.")
            return
        label = self._product_labels.get(pid, pid)
        update_balance(cid, pid, -amount, meta={"product_name": label})
        self._set_status(f"Entregados {amount} de {label} a favor de {self.cb_client.currentText()}.")
        self.reload_data()
        self.balance_changed.emit()

    # ---------------------------------------------------------------- utilities
    def _set_status(self, message: str, success: bool = True) -> None:
        color = "#0a7" if success else "#c00"
        self.lbl_status.setText(f"<small style='color:{color}'>{message}</small>")
