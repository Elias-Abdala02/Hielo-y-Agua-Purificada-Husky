from __future__ import annotations

from datetime import datetime
from typing import Dict, Any, List

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QGroupBox,
    QFormLayout,
    QComboBox,
    QSpinBox,
    QDoubleSpinBox,
    QMessageBox,
    QInputDialog,
    QPlainTextEdit,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
)

from core.storage import load_pricing, save_pricing
from core.pricing import refresh_config
from core.inventory import add_entry, add_exit, get_recent_entries, get_product_totals
from core.auth import verify_biometrics, verify_pin, is_admin_user
from ui.dialogs import LockDialog


class InventoryPage(QWidget):
    """Gestión de inventario con resumen, entradas y salidas protegidas."""

    products_changed = pyqtSignal()
    movement_recorded = pyqtSignal(dict)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._pricing_data: Dict[str, Any] = {}
        self._products: List[Dict[str, Any]] = []
        self._build_ui()
        self.reload_products()
        self._load_recent_entries()
        self._refresh_totals()

    # ------------------------------------------------------------------ UI
    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(12)

        root.addWidget(self._build_summary_box())
        root.addWidget(self._build_products_box())
        root.addLayout(self._build_forms_row())
        root.addWidget(self._build_history_box())
        root.addStretch(1)

    def _build_summary_box(self) -> QWidget:
        box = QGroupBox("Resumen por producto")
        layout = QVBoxLayout(box)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(6)

        self.tbl_totals = QTableWidget(0, 4)
        self.tbl_totals.setHorizontalHeaderLabels(
            ["Producto", "Total acumulado", "Entradas hoy", "Salidas hoy"]
        )
        header = self.tbl_totals.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for col in (1, 2, 3):
            header.setSectionResizeMode(col, QHeaderView.ResizeMode.ResizeToContents)
        self.tbl_totals.verticalHeader().setVisible(False)
        self.tbl_totals.setAlternatingRowColors(True)
        self.tbl_totals.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tbl_totals.setMinimumHeight(200)
        layout.addWidget(self.tbl_totals, 1)
        return box

    def _build_products_box(self) -> QWidget:
        box = QGroupBox("Productos disponibles")
        layout = QVBoxLayout(box)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)

        layout.addWidget(QLabel("La lista se sincroniza con la configuración de precios."))
        self.lst_products = QListWidget()
        self.lst_products.setAlternatingRowColors(True)
        self.lst_products.setSelectionMode(QListWidget.SelectionMode.SingleSelection)
        layout.addWidget(self.lst_products, 1)

        btn_row = QHBoxLayout()
        self.btn_add_product = QPushButton("Agregar producto")
        self.btn_add_product.clicked.connect(self._on_add_product)
        btn_row.addWidget(self.btn_add_product)
        self.btn_del_product = QPushButton("Eliminar seleccionado")
        self.btn_del_product.clicked.connect(self._on_delete_product)
        btn_row.addWidget(self.btn_del_product)
        btn_row.addStretch(1)
        layout.addLayout(btn_row)

        return box

    def _build_entry_box(self) -> QWidget:
        box = QGroupBox("Registrar entrada de inventario")
        layout = QFormLayout(box)
        layout.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)

        self.cb_entry_product = QComboBox()
        layout.addRow("Producto", self.cb_entry_product)

        self.sp_entry_quantity = QSpinBox()
        self.sp_entry_quantity.setRange(1, 1_000_000)
        self.sp_entry_quantity.setValue(10)
        layout.addRow("Cantidad", self.sp_entry_quantity)

        self.cb_source = QComboBox()
        self.cb_source.addItem("Producido", "produced")
        self.cb_source.addItem("Comprado", "purchased")
        self.cb_source.currentIndexChanged.connect(self._on_source_changed)
        layout.addRow("Origen", self.cb_source)

        self.lbl_unit_cost = QLabel("Costo unitario ($)")
        self.sp_unit_cost = QDoubleSpinBox()
        self.sp_unit_cost.setRange(0.0, 1_000_000_000.0)
        self.sp_unit_cost.setDecimals(2)
        self.sp_unit_cost.setValue(0.0)
        layout.addRow(self.lbl_unit_cost, self.sp_unit_cost)

        actions = QHBoxLayout()
        self.btn_add_entry = QPushButton("Guardar entrada")
        self.btn_add_entry.clicked.connect(self._on_add_entry)
        actions.addWidget(self.btn_add_entry)
        self.btn_clear_entry = QPushButton("Limpiar")
        self.btn_clear_entry.clicked.connect(self._clear_entry_form)
        actions.addWidget(self.btn_clear_entry)
        actions.addStretch(1)
        layout.addRow(actions)

        self.lbl_entry_status = QLabel("")
        self.lbl_entry_status.setStyleSheet("color:#0a7;")
        layout.addRow(self.lbl_entry_status)

        self._on_source_changed()
        return box

    def _build_exit_box(self) -> QWidget:
        box = QGroupBox("Registrar salida de inventario (requiere autorización)")
        layout = QFormLayout(box)
        layout.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)

        self.cb_exit_product = QComboBox()
        layout.addRow("Producto", self.cb_exit_product)

        self.sp_exit_quantity = QSpinBox()
        self.sp_exit_quantity.setRange(1, 1_000_000)
        self.sp_exit_quantity.setValue(1)
        layout.addRow("Cantidad", self.sp_exit_quantity)

        self.txt_exit_reason = QPlainTextEdit()
        self.txt_exit_reason.setPlaceholderText("Motivo de la salida (obligatorio)")
        self.txt_exit_reason.setMaximumBlockCount(5)
        self.txt_exit_reason.setFixedHeight(70)
        layout.addRow("Motivo", self.txt_exit_reason)

        actions = QHBoxLayout()
        self.btn_add_exit = QPushButton("Autorizar y registrar salida")
        self.btn_add_exit.clicked.connect(self._on_add_exit)
        actions.addWidget(self.btn_add_exit)
        self.btn_clear_exit = QPushButton("Limpiar")
        self.btn_clear_exit.clicked.connect(self._clear_exit_form)
        actions.addWidget(self.btn_clear_exit)
        actions.addStretch(1)
        layout.addRow(actions)

        self.lbl_exit_status = QLabel("")
        self.lbl_exit_status.setStyleSheet("color:#0a7;")
        layout.addRow(self.lbl_exit_status)

        return box

    def _build_forms_row(self) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(12)
        entry_box = self._build_entry_box()
        exit_box = self._build_exit_box()
        entry_box.setSizePolicy(entry_box.sizePolicy().horizontalPolicy(), entry_box.sizePolicy().verticalPolicy())
        exit_box.setSizePolicy(exit_box.sizePolicy().horizontalPolicy(), exit_box.sizePolicy().verticalPolicy())
        row.addWidget(entry_box, 1)
        row.addWidget(exit_box, 1)
        return row

    def _build_history_box(self) -> QWidget:
        box = QGroupBox("Historial reciente")
        layout = QVBoxLayout(box)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(6)

        layout.addWidget(QLabel("Selecciona una entrada o salida para reutilizar sus datos (últimas 3)."))

        self.lst_recent = QListWidget()
        self.lst_recent.setAlternatingRowColors(True)
        self.lst_recent.setSelectionMode(QListWidget.SelectionMode.SingleSelection)
        self.lst_recent.itemClicked.connect(self._apply_recent_entry)
        layout.addWidget(self.lst_recent, 1)

        return box

    # ---------------------------------------------------------------- data helpers
    def reload_products(self) -> None:
        """Recarga productos desde pricing.json y refresca controles."""
        self._pricing_data = load_pricing()
        self._products = list(self._pricing_data.get("products", []))
        self._products.sort(key=lambda p: p.get("name") or "")

        self.lst_products.clear()
        for product in self._products:
            item = QListWidgetItem(product.get("name") or product.get("id") or "Producto")
            item.setData(Qt.ItemDataRole.UserRole, product)
            self.lst_products.addItem(item)

        combos = [(self.cb_entry_product, self.cb_entry_product.currentData()), (self.cb_exit_product, self.cb_exit_product.currentData())]
        for combo, current_id in combos:
            combo.blockSignals(True)
            combo.clear()
            for product in self._products:
                combo.addItem(product.get("name") or product.get("id"), product.get("id"))
            combo.blockSignals(False)
            if current_id:
                idx = combo.findData(current_id)
                if idx != -1:
                    combo.setCurrentIndex(idx)
            if combo.currentIndex() == -1 and combo.count() > 0:
                combo.setCurrentIndex(0)

        self._refresh_totals()

    def _load_recent_entries(self) -> None:
        self.lst_recent.clear()
        for entry in get_recent_entries(limit=3):
            product = entry.get("product_name") or entry.get("product_id")
            quantity = entry.get("quantity")
            kind = entry.get("kind") or "entry"
            prefix = "Entrada" if kind != "exit" else "Salida"
            label = f"{prefix}: {product} — {quantity}"
            if kind == "entry":
                source = entry.get("source")
                if source:
                    label += f" ({'Comprado' if source == 'purchased' else 'Producido'})"
                unit_cost = entry.get("unit_cost")
                if unit_cost not in (None, ""):
                    label += f" · ${float(unit_cost):,.2f}"
            else:
                reason = entry.get("reason") or entry.get("notes")
                if reason:
                    label += f" · {reason}"
            ts = entry.get("created_at")
            if ts:
                try:
                    dt = datetime.fromisoformat(ts)
                    label += f" — {dt.strftime('%d/%m %H:%M')}"
                except Exception:
                    pass
            item = QListWidgetItem(label)
            item.setData(Qt.ItemDataRole.UserRole, entry)
            self.lst_recent.addItem(item)

    def _refresh_totals(self) -> None:
        stats = get_product_totals()
        stats_map = {item["product_id"]: item for item in stats}

        rows = []
        seen = set()
        for product in self._products:
            pid = product.get("id")
            info = stats_map.get(pid, {"product_name": product.get("name") or pid, "total": 0, "today_in": 0, "today_out": 0})
            if pid:
                seen.add(pid)
            rows.append(
                (
                    info.get("product_name") or pid,
                    int(info.get("total") or 0),
                    int(info.get("today_in") or 0),
                    int(info.get("today_out") or 0),
                )
            )

        for pid, info in stats_map.items():
            if pid in seen:
                continue
            rows.append(
                (
                    info.get("product_name") or pid,
                    int(info.get("total") or 0),
                    int(info.get("today_in") or 0),
                    int(info.get("today_out") or 0),
                )
            )

        self.tbl_totals.setRowCount(len(rows))
        for r, data in enumerate(rows):
            for c, value in enumerate(data):
                item = QTableWidgetItem(str(value))
                if c == 0:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
                else:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.tbl_totals.setItem(r, c, item)

    # -------------------------------------------------------------- product actions
    def _generate_product_id(self, name: str) -> str:
        base = "".join(ch.lower() if ch.isalnum() else "_" for ch in name).strip("_")
        base = base or "producto"
        existing_ids = {p.get("id") for p in self._products}
        candidate = base
        suffix = 1
        while candidate in existing_ids:
            candidate = f"{base}_{suffix}"
            suffix += 1
        return candidate

    def _on_add_product(self) -> None:
        name, ok = QInputDialog.getText(self, "Nuevo producto", "Nombre del producto:")
        if not ok:
            return
        name = name.strip()
        if not name:
            QMessageBox.warning(self, "Nombre requerido", "Ingresa un nombre válido.")
            return
        for product in self._products:
            if (product.get("name") or "").strip().lower() == name.lower():
                QMessageBox.warning(self, "Duplicado", "Ya existe un producto con ese nombre.")
                return

        pricing = load_pricing()
        new_id = self._generate_product_id(name)
        pricing.setdefault("products", []).append(
            {
                "id": new_id,
                "name": name,
                "enabled": True,
                "tiers": [[1, 10**9, 0.0]],
            }
        )
        shipping = pricing.setdefault("shipping", {})
        min_for_delivery = shipping.setdefault("min_for_delivery", {})
        min_for_delivery[new_id] = 0

        save_pricing(pricing)
        refresh_config(pricing)
        self.reload_products()
        self.products_changed.emit()
        self._set_status(self.lbl_entry_status, f"Producto “{name}” agregado.", success=True)

    def _on_delete_product(self) -> None:
        item = self.lst_products.currentItem()
        if not item:
            QMessageBox.information(self, "Selecciona un producto", "Elige un producto a eliminar.")
            return
        product = item.data(Qt.ItemDataRole.UserRole) or {}
        name = product.get("name") or product.get("id")
        if (
            QMessageBox.question(
                self,
                "Confirmar eliminación",
                f"¿Eliminar el producto “{name}”? Esta acción lo quitará también de la configuración de precios.",
            )
            != QMessageBox.StandardButton.Yes
        ):
            return

        pricing = load_pricing()
        products = pricing.get("products", [])
        pricing["products"] = [p for p in products if p.get("id") != product.get("id")]
        shipping = pricing.setdefault("shipping", {})
        min_for_delivery = shipping.setdefault("min_for_delivery", {})
        min_for_delivery.pop(product.get("id"), None)

        save_pricing(pricing)
        refresh_config(pricing)
        self.reload_products()
        self.products_changed.emit()
        self._set_status(self.lbl_entry_status, f"Producto “{name}” eliminado.", success=True)

    # -------------------------------------------------------------- entry actions
    def _on_source_changed(self) -> None:
        source = self.cb_source.currentData()
        is_purchase = source == "purchased"
        self.sp_unit_cost.setEnabled(is_purchase)
        self.sp_unit_cost.setVisible(is_purchase)
        self.lbl_unit_cost.setVisible(is_purchase)

    def _clear_entry_form(self) -> None:
        if self.cb_entry_product.count() > 0:
            self.cb_entry_product.setCurrentIndex(0)
        self.sp_entry_quantity.setValue(10)
        self.cb_source.setCurrentIndex(0)
        self.sp_unit_cost.setValue(0.0)
        self._set_status(self.lbl_entry_status, "")

    def _on_add_entry(self) -> None:
        if self.cb_entry_product.count() == 0:
            QMessageBox.warning(self, "Sin productos", "No hay productos disponibles. Agrega uno primero.")
            return
        product_id = self.cb_entry_product.currentData()
        product_name = self.cb_entry_product.currentText()
        quantity = self.sp_entry_quantity.value()
        source = self.cb_source.currentData()
        unit_cost = self.sp_unit_cost.value() if source == "purchased" else None

        entry = {
            "product_id": product_id,
            "product_name": product_name,
            "quantity": quantity,
            "source": source,
            "unit_cost": unit_cost,
        }
        stored = add_entry(entry)
        if not stored:
            QMessageBox.warning(self, "No se pudo guardar", "Verifica los datos ingresados.")
            return

        self.movement_recorded.emit(stored)
        self._set_status(
            self.lbl_entry_status,
            f"Entrada registrada: {quantity} de {product_name} ({'comprado' if source == 'purchased' else 'producido'}).",
            success=True,
        )
        self._load_recent_entries()
        self._refresh_totals()

    # -------------------------------------------------------------- exit actions
    def _clear_exit_form(self) -> None:
        if self.cb_exit_product.count() > 0:
            self.cb_exit_product.setCurrentIndex(0)
        self.sp_exit_quantity.setValue(1)
        self.txt_exit_reason.clear()
        self._set_status(self.lbl_exit_status, "")

    def _authorize_exit(self) -> bool:
        if not is_admin_user():
            QMessageBox.warning(self, "Acceso denegado", "Solo un usuario administrador puede autorizar salidas.")
            return False
        bio = verify_biometrics("Autorizar salida de inventario")
        if bio is True:
            return True
        dialog = LockDialog(self)
        if dialog.exec() == dialog.DialogCode.Accepted and verify_pin(dialog.value()):
            return True
        QMessageBox.warning(self, "Autorización fallida", "No se pudo validar la identidad.")
        return False

    def _on_add_exit(self) -> None:
        if self.cb_exit_product.count() == 0:
            QMessageBox.warning(self, "Sin productos", "No hay productos disponibles. Agrega uno primero.")
            return
        reason = self.txt_exit_reason.toPlainText().strip()
        if not reason:
            QMessageBox.warning(self, "Motivo requerido", "Debes especificar el motivo de la salida.")
            return
        if not self._authorize_exit():
            return

        product_id = self.cb_exit_product.currentData()
        product_name = self.cb_exit_product.currentText()
        quantity = self.sp_exit_quantity.value()

        record = {
            "product_id": product_id,
            "product_name": product_name,
            "quantity": quantity,
            "reason": reason,
        }
        stored = add_exit(record)
        if not stored:
            QMessageBox.warning(self, "No se pudo guardar", "Verifica los datos ingresados.")
            return

        self.movement_recorded.emit(stored)
        self._set_status(
            self.lbl_exit_status,
            f"Salida registrada: {quantity} de {product_name}. Motivo: {reason}.",
            success=True,
        )
        self._load_recent_entries()
        self._refresh_totals()

    # -------------------------------------------------------------- history helpers
    def _apply_recent_entry(self, item: QListWidgetItem) -> None:
        entry = item.data(Qt.ItemDataRole.UserRole) or {}
        kind = entry.get("kind") or "entry"
        product_id = entry.get("product_id")
        if kind == "exit":
            if product_id:
                idx = self.cb_exit_product.findData(product_id)
                if idx != -1:
                    self.cb_exit_product.setCurrentIndex(idx)
            quantity = entry.get("quantity")
            if isinstance(quantity, int) and quantity > 0:
                self.sp_exit_quantity.setValue(quantity)
            reason = entry.get("reason") or entry.get("notes")
            if reason:
                self.txt_exit_reason.setPlainText(str(reason))
            self._set_status(self.lbl_exit_status, "Plantilla aplicada a salida.", success=True)
        else:
            if product_id:
                idx = self.cb_entry_product.findData(product_id)
                if idx != -1:
                    self.cb_entry_product.setCurrentIndex(idx)
            quantity = entry.get("quantity")
            if isinstance(quantity, int) and quantity > 0:
                self.sp_entry_quantity.setValue(quantity)
            source = entry.get("source") or "produced"
            idx = self.cb_source.findData(source)
            if idx != -1:
                self.cb_source.setCurrentIndex(idx)
            unit_cost = entry.get("unit_cost")
            if isinstance(unit_cost, (int, float)):
                self.sp_unit_cost.setValue(float(unit_cost))
            self._set_status(self.lbl_entry_status, "Plantilla aplicada a entrada.", success=True)

    # ---------------------------------------------------------------- utilities
    def _set_status(self, label: QLabel, message: str, *, success: bool | None = None) -> None:
        if not message:
            label.clear()
            return
        if success is None:
            color = "#666"
        else:
            color = "#0a7" if success else "#c00"
        label.setStyleSheet(f"color:{color};")
        label.setText(message)
