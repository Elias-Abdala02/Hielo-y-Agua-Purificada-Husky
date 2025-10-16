from PyQt6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QFormLayout,
    QLineEdit,
    QPlainTextEdit,
    QTableWidget,
    QTableWidgetItem,
    QHBoxLayout,
    QPushButton,
    QLabel,
)
from PyQt6.QtCore import Qt, pyqtSignal

from core.company import load_company, save_company, refresh_company


class CompanyPage(QWidget):
    """Editor de datos de la empresa (sección Empresa)."""

    saved = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._data = load_company()
        self._build_ui()
        self.load_into_widgets()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)

        layout.addWidget(QLabel("<b>Información general</b>"))

        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        self.txt_name = QLineEdit()
        self.txt_address = QPlainTextEdit()
        self.txt_address.setPlaceholderText("Dirección de la empresa")
        self.txt_address.setMaximumBlockCount(10)
        self.txt_notes = QPlainTextEdit()
        self.txt_notes.setPlaceholderText("Notas adicionales o leyendas para la cotización")
        self.txt_notes.setMaximumBlockCount(20)
        form.addRow("Nombre", self.txt_name)
        self.lbl_address_hint = QLabel(
            "<small style='color:#000'>Solo el texto dentro de corchetes [ ] aparecerá en la cotización.</small>"
        )
        form.addRow("Dirección", self.txt_address)
        form.addRow("", self.lbl_address_hint)
        form.addRow("Notas", self.txt_notes)
        layout.addLayout(form)

        layout.addWidget(QLabel("<b>Teléfonos</b>"))
        self.tbl_phones = self._build_table(["Etiqueta", "Número", "Mostrar"])
        layout.addWidget(self.tbl_phones)
        layout.addLayout(self._build_table_actions(self.tbl_phones, add_callback=self.add_phone, remove_callback=self.remove_phone))

        layout.addWidget(QLabel("<b>Correos electrónicos</b>"))
        self.tbl_emails = self._build_table(["Etiqueta", "Correo", "Mostrar"])
        layout.addWidget(self.tbl_emails)
        layout.addLayout(self._build_table_actions(self.tbl_emails, add_callback=self.add_email, remove_callback=self.remove_email))

        layout.addWidget(QLabel("<b>Campos personalizados</b>"))
        self.tbl_custom = self._build_table(["Etiqueta", "Valor", "Mostrar"])
        layout.addWidget(self.tbl_custom)
        layout.addLayout(self._build_table_actions(self.tbl_custom, add_callback=self.add_custom_field, remove_callback=self.remove_custom_field))

        actions = QHBoxLayout()
        self.btn_reload = QPushButton("Deshacer cambios")
        self.btn_reload.clicked.connect(self.do_reload)
        self.btn_save = QPushButton("Guardar")
        self.btn_save.clicked.connect(self.do_save)
        actions.addStretch(1)
        actions.addWidget(self.btn_reload)
        actions.addWidget(self.btn_save)
        layout.addLayout(actions)

    def _build_table(self, headers):
        table = QTableWidget(0, len(headers))
        table.setHorizontalHeaderLabels(headers)
        table.horizontalHeader().setStretchLastSection(True)
        table.verticalHeader().setVisible(False)
        table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        table.setAlternatingRowColors(True)
        table.setEditTriggers(QTableWidget.EditTrigger.DoubleClicked | QTableWidget.EditTrigger.EditKeyPressed)
        return table

    def _build_table_actions(self, table, add_callback, remove_callback):
        layout = QHBoxLayout()
        btn_add = QPushButton("Agregar")
        btn_add.clicked.connect(add_callback)
        btn_remove = QPushButton("Eliminar")
        btn_remove.clicked.connect(remove_callback)
        btn_remove.setEnabled(False)
        layout.addWidget(btn_add)
        layout.addWidget(btn_remove)
        layout.addStretch(1)

        def update_buttons():
            selection = table.selectionModel()
            btn_remove.setEnabled(bool(selection and selection.hasSelection()))

        table.itemSelectionChanged.connect(update_buttons)
        return layout

    def load_into_widgets(self):
        self.txt_name.setText(self._data.get("name", ""))
        self.txt_address.setPlainText(self._data.get("address", ""))
        self.txt_notes.setPlainText(self._data.get("notes", ""))

        self._fill_table(self.tbl_phones, self._data.get("phones", []), ["label", "number"])
        self._fill_table(self.tbl_emails, self._data.get("emails", []), ["label", "email"])
        self._fill_table(self.tbl_custom, self._data.get("custom_fields", []), ["label", "value"])

    def _fill_table(self, table, entries, keys):
        table.setRowCount(0)
        for entry in entries:
            row = table.rowCount()
            table.insertRow(row)
            for col, key in enumerate(keys):
                item = QTableWidgetItem(entry.get(key, ""))
                table.setItem(row, col, item)
            include_item = QTableWidgetItem()
            include_item.setFlags(include_item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            include_item.setCheckState(
                Qt.CheckState.Checked if entry.get("include", False) else Qt.CheckState.Unchecked
            )
            include_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            table.setItem(row, len(keys), include_item)

    def _add_row(self, table):
        row = table.rowCount()
        table.insertRow(row)
        columns = table.columnCount()
        for col in range(columns):
            if col == columns - 1:
                include_item = QTableWidgetItem()
                include_item.setFlags(include_item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                include_item.setCheckState(Qt.CheckState.Checked)
                include_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                table.setItem(row, col, include_item)
            else:
                table.setItem(row, col, QTableWidgetItem(""))
        table.setCurrentCell(row, 0)

    def add_phone(self):
        self._add_row(self.tbl_phones)

    def remove_phone(self):
        self._remove_selected(self.tbl_phones)

    def add_email(self):
        self._add_row(self.tbl_emails)

    def remove_email(self):
        self._remove_selected(self.tbl_emails)

    def add_custom_field(self):
        self._add_row(self.tbl_custom)

    def remove_custom_field(self):
        self._remove_selected(self.tbl_custom)

    def _remove_selected(self, table):
        row = table.currentRow()
        if row >= 0:
            table.removeRow(row)

    def save_from_widgets(self):
        self._data["name"] = self.txt_name.text().strip()
        self._data["address"] = self.txt_address.toPlainText().strip()
        self._data["notes"] = self.txt_notes.toPlainText().strip()
        self._data["phones"] = self._collect_table(self.tbl_phones, ["label", "number"])
        self._data["emails"] = self._collect_table(self.tbl_emails, ["label", "email"])
        self._data["custom_fields"] = self._collect_table(self.tbl_custom, ["label", "value"])

    def _collect_table(self, table, keys):
        entries = []
        col_include = table.columnCount() - 1
        for row in range(table.rowCount()):
            entry = {}
            skip = True
            for col, key in enumerate(keys):
                item = table.item(row, col)
                value = item.text().strip() if item else ""
                entry[key] = value
                if value:
                    skip = False
            include_item = table.item(row, col_include)
            include = bool(include_item and include_item.checkState() == Qt.CheckState.Checked)
            entry["include"] = include
            if not skip:
                entries.append(entry)
        return entries

    def do_reload(self):
        self._data = load_company()
        self.load_into_widgets()

    def do_save(self):
        self.save_from_widgets()
        save_company(self._data)
        self._data = refresh_company(self._data)
        self.saved.emit()
