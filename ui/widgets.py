from PyQt6.QtWidgets import QWidget, QLineEdit, QLabel
from PyQt6.QtCore import Qt


def make_output_row(layout, row, label):
    """Agrega una fila de salida (label + readonly QLineEdit) al grid y devuelve el campo."""
    layout.addWidget(QLabel(label), row, 0)
    field = QLineEdit()
    field.setAlignment(Qt.AlignmentFlag.AlignRight)
    field.setReadOnly(True)
    layout.addWidget(field, row, 1, 1, 3)
    return field
