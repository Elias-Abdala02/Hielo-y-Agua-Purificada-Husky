from PyQt6.QtWidgets import (
    QWidget,
    QLabel,
    QHBoxLayout,
    QVBoxLayout,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QFormLayout,
    QDoubleSpinBox,
    QTreeWidget,
    QTreeWidgetItem,
    QListWidget,
)
from PyQt6.QtCore import Qt, pyqtSignal

from core.storage import load_pricing, save_pricing


class PricingEditor(QWidget):
    """Widget que contiene el editor de precios (tiers, envio, min por producto).

    Emite la señal `saved` cuando el usuario guarda la configuración.
    """

    saved = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._pricing_edit = load_pricing()
        self._loading = False
        self._current_product_idx = None
        self._build_ui()
        self.load_into_widgets()

    def _build_ui(self):
        vbox = QVBoxLayout(self)
        vbox.setContentsMargins(0, 0, 0, 0)
        vbox.setSpacing(8)

        vbox.addWidget(QLabel("<b>Productos</b>"))

        row = QHBoxLayout()
        vbox.addLayout(row)

        # Left: products list
        self.lst_products = QListWidget()
        row.addWidget(self.lst_products, 1)

        left_btns = QVBoxLayout()
        self.btn_add_prod = QPushButton("Agregar producto")
        self.btn_del_prod = QPushButton("Eliminar producto")
        self.btn_rename = QPushButton("Renombrar")
        left_btns.addWidget(self.btn_add_prod)
        left_btns.addWidget(self.btn_del_prod)
        left_btns.addWidget(self.btn_rename)
        left_btns.addStretch(1)
        row.addLayout(left_btns)

        # Right: tiers + shipping
        right = QVBoxLayout()
        row.addLayout(right, 3)

        right.addWidget(QLabel("<b>Intervalos (Desde, Hasta, Precio)</b>"))
        self.tbl_tiers = QTableWidget(0, 3)
        self.tbl_tiers.setHorizontalHeaderLabels(["Desde", "Hasta", "Precio"])
        self.tbl_tiers.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        right.addWidget(self.tbl_tiers)

        tiers_btns = QHBoxLayout()
        self.btn_add_tier = QPushButton("Agregar intervalo")
        self.btn_del_tier = QPushButton("Eliminar intervalo")
        tiers_btns.addWidget(self.btn_add_tier)
        tiers_btns.addWidget(self.btn_del_tier)
        tiers_btns.addStretch(1)
        right.addLayout(tiers_btns)

        right.addWidget(QLabel("<b>Envío</b>"))
        frm = QFormLayout()
        self.sp_flat = QDoubleSpinBox()
        self.sp_flat.setRange(0, 1e9)
        self.sp_flat.setDecimals(2)
        self.sp_until = QDoubleSpinBox()
        self.sp_until.setRange(0, 1e6)
        self.sp_until.setDecimals(2)
        self.sp_extra = QDoubleSpinBox()
        self.sp_extra.setRange(0, 1e9)
        self.sp_extra.setDecimals(2)
        frm.addRow("Tarifa plana ($):", self.sp_flat)
        frm.addRow("Hasta (km):", self.sp_until)
        frm.addRow("Extra por km ($):", self.sp_extra)
        right.addLayout(frm)

        right.addWidget(QLabel("<b>Mínimo para envío por producto</b>"))
        self.tree_min = QTreeWidget()
        self.tree_min.setHeaderLabels(["Producto", "Mínimo"])
        right.addWidget(self.tree_min)

        actions = QHBoxLayout()
        self.btn_reload = QPushButton("Deshacer cambios")
        self.btn_save = QPushButton("Guardar")
        actions.addWidget(self.btn_reload)
        actions.addWidget(self.btn_save)
        actions.addStretch(1)
        right.addLayout(actions)

        # Conexiones
        self.btn_add_prod.clicked.connect(self.add_product)
        self.btn_del_prod.clicked.connect(self.del_product)
        self.btn_rename.clicked.connect(self.rename_product)
        self.btn_add_tier.clicked.connect(self.add_tier)
        self.btn_del_tier.clicked.connect(self.del_tier)
        self.btn_reload.clicked.connect(self.do_reload)
        self.btn_save.clicked.connect(self.do_save)
        self.lst_products.currentRowChanged.connect(self.on_select_product)

    # ---- Carga / Guardado ----
    def load_into_widgets(self, target_idx=None):
        self._loading = True
        s = self._pricing_edit["shipping"]
        self.sp_flat.setValue(float(s["flat_rate"]))
        self.sp_until.setValue(float(s["flat_until_km"]))
        self.sp_extra.setValue(float(s["extra_per_km"]))

        self.tree_min.clear()
        mfd = s.get("min_for_delivery", {})
        for p in self._pricing_edit["products"]:
            pid, name = p["id"], p["name"]
            item = QTreeWidgetItem([name, str(int(mfd.get(pid, 0)))])
            item.setData(0, Qt.ItemDataRole.UserRole, pid)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsEditable)
            self.tree_min.addTopLevelItem(item)

        prev_idx = target_idx if target_idx is not None else self._current_product_idx

        self.lst_products.blockSignals(True)
        self.lst_products.clear()
        for p in self._pricing_edit["products"]:
            self.lst_products.addItem(p["name"])
        self.lst_products.blockSignals(False)

        if self.lst_products.count() > 0:
            if prev_idx is None:
                prev_idx = 0
            prev_idx = max(0, min(prev_idx, self.lst_products.count() - 1))
            self.lst_products.setCurrentRow(prev_idx)
            self._current_product_idx = self.current_product_idx()
            self.load_selected_product_tiers(self._current_product_idx)
        else:
            self._current_product_idx = None
            self.tbl_tiers.setRowCount(0)
        self._loading = False

    def load_selected_product_tiers(self, idx=None):
        self.tbl_tiers.setRowCount(0)
        if idx is None or not (0 <= idx < len(self._pricing_edit["products"])):
            return
        tiers = self._pricing_edit["products"][idx]["tiers"]
        for lo, hi, price in tiers:
            r = self.tbl_tiers.rowCount()
            self.tbl_tiers.insertRow(r)
            for c, val in enumerate([lo, hi, price]):
                item = QTableWidgetItem(str(val))
                if c < 2:
                    item.setData(Qt.ItemDataRole.EditRole, int(val))
                else:
                    item.setData(Qt.ItemDataRole.EditRole, float(val))
                self.tbl_tiers.setItem(r, c, item)

    def current_product_idx(self):
        r = self.lst_products.currentRow()
        return r if 0 <= r < len(self._pricing_edit["products"]) else None

    def save_from_widgets(self, idx=None):
        if idx is None:
            idx = self.current_product_idx()
        if idx is None or not (0 <= idx < len(self._pricing_edit["products"])):
            return
        s = self._pricing_edit["shipping"]
        s["flat_rate"] = float(self.sp_flat.value())
        s["flat_until_km"] = float(self.sp_until.value())
        s["extra_per_km"] = float(self.sp_extra.value())
        mfd = {}
        for i in range(self.tree_min.topLevelItemCount()):
            it = self.tree_min.topLevelItem(i)
            pid = it.data(0, Qt.ItemDataRole.UserRole)
            if pid:
                try:
                    mfd[pid] = int(it.text(1))
                except Exception:
                    mfd[pid] = 0
        s["min_for_delivery"] = mfd

        tiers = []
        for r in range(self.tbl_tiers.rowCount()):
            row_items = [self.tbl_tiers.item(r, c) for c in range(3)]
            if any(it is None or not it.text().strip() for it in row_items):
                continue
            try:
                lo = int(float(row_items[0].text()))
                hi = int(float(row_items[1].text()))
                price = float(row_items[2].text())
                if lo <= 0 or hi < lo or price < 0:
                    continue
                tiers.append([lo, hi, price])
            except Exception:
                continue
        tiers.sort(key=lambda x: x[0])
        self._pricing_edit["products"][idx]["tiers"] = tiers or [[1, 10**9, 0.0]]

    # ---- Acciones ----
    def add_product(self):
        self.save_from_widgets(self._current_product_idx)
        base_name = "Nuevo producto"
        name = base_name
        existing = {p["name"] for p in self._pricing_edit["products"]}
        i = 1
        while name in existing:
            i += 1
            name = f"{base_name} {i}"
        existing_ids = {p["id"] for p in self._pricing_edit["products"]}
        pid_idx = 1
        pid = f"prod_{pid_idx}"
        while pid in existing_ids:
            pid_idx += 1
            pid = f"prod_{pid_idx}"
        self._pricing_edit["products"].append(
            {"id": pid, "name": name, "enabled": True, "tiers": [[1, 10**9, 0.0]]}
        )
        self.load_into_widgets(target_idx=len(self._pricing_edit["products"]) - 1)

    def del_product(self):
        idx = self.current_product_idx()
        if idx is None:
            return
        self.save_from_widgets(idx)
        del self._pricing_edit["products"][idx]
        new_len = len(self._pricing_edit["products"])
        target_idx = idx if idx < new_len else new_len - 1
        self.load_into_widgets(target_idx=target_idx if target_idx >= 0 else None)

    def rename_product(self):
        idx = self.current_product_idx()
        if idx is None:
            return
        from PyQt6.QtWidgets import QInputDialog

        current_name = self._pricing_edit["products"][idx]["name"]
        name, ok = QInputDialog.getText(self, "Renombrar producto", "Nombre:", text=current_name)
        if ok and name.strip():
            self._pricing_edit["products"][idx]["name"] = name.strip()
            self.load_into_widgets(target_idx=idx)

    def add_tier(self):
        self.tbl_tiers.insertRow(self.tbl_tiers.rowCount())
        for c in range(3):
            self.tbl_tiers.setItem(self.tbl_tiers.rowCount() - 1, c, QTableWidgetItem(""))

    def del_tier(self):
        r = self.tbl_tiers.currentRow()
        if r >= 0:
            self.tbl_tiers.removeRow(r)

    def on_select_product(self, row: int):
        if self._loading:
            return
        prev_idx = self._current_product_idx
        if prev_idx is not None:
            self.save_from_widgets(prev_idx)
        if 0 <= row < len(self._pricing_edit["products"]):
            self._current_product_idx = row
        else:
            self._current_product_idx = None
        self.load_selected_product_tiers(self._current_product_idx)

    def do_reload(self):
        self._pricing_edit = load_pricing()
        self.load_into_widgets()

    def do_save(self):
        self.save_from_widgets(self._current_product_idx)
        save_pricing(self._pricing_edit)
        self.saved.emit()

    def get_pricing(self):
        return self._pricing_edit
