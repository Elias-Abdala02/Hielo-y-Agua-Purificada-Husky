from PyQt6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QToolButton, QDialog
from PyQt6.QtCore import Qt, QTimer
from core.auth import is_admin_user
from core.auth import verify_biometrics, verify_pin
from ui.dialogs import LockDialog

class LockableSection(QWidget):
    def __init__(self, title_html: str, content_builder, parent=None):
        super().__init__(parent)
        self._locked = True

        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(8)

        # Topbar
        top = QHBoxLayout()
        self.lock_btn = QToolButton()
        self.lock_btn.setText("🔒")
        self.lock_btn.setToolTip("Desbloquear")
        self.lock_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.lock_btn.clicked.connect(self._toggle_lock)

        top.addWidget(self.lock_btn, 0, Qt.AlignmentFlag.AlignLeft)
        top.addWidget(QLabel(f"<h3 style='margin:0'>{title_html}</h3>"))
        top.addStretch(1)
        v.addLayout(top)

        # Contenido real
        self.content = QWidget()
        self.content_layout = QVBoxLayout(self.content)
        self.content_layout.setContentsMargins(0, 0, 0, 0)
        self.content_layout.setSpacing(12)

        content_builder(self.content_layout)
        v.addWidget(self.content, 1)
        self.set_locked(True)

    def set_locked(self, locked: bool):
        self._locked = locked
        self.content.setDisabled(locked)
        if locked:
            self.lock_btn.setText("🔒")
            self.lock_btn.setToolTip("Desbloquear")
        else:
            self.lock_btn.setText("🔓")
            self.lock_btn.setToolTip("Bloquear")

    def _toggle_lock(self):
        if self._locked:
            # Role check: solo admins del Mac
            if not is_admin_user():
                self.lock_btn.setToolTip(
                    "Acceso denegado: se requiere usuario administrador"
                )
                self.lock_btn.setText("⛔")
                QTimer.singleShot(700, lambda: self.lock_btn.setText("🔒"))
                return

            # 1) Biometría (macOS)
            bio = verify_biometrics("Desbloquear sección protegida")
            if bio is True:
                self.set_locked(False)
                return
            # 2) PIN de respaldo
            dlg = LockDialog(self)
            if dlg.exec() == QDialog.DialogCode.Accepted and verify_pin(dlg.value()):
                self.set_locked(False)
            else:
                self.lock_btn.setText("⛔")
                QTimer.singleShot(700, lambda: self.lock_btn.setText("🔒"))
        else:
            self.set_locked(True)
