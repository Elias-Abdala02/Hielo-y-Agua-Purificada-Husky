import sys

from PyQt6.QtWidgets import QApplication, QMessageBox, QDialog

from core.bootstrap import DatabaseInitializationError, ensure_schema
from core import session
from core.users import change_password, get_user
from ui.change_password_dialog import ChangePasswordDialog
from ui.login_dialog import LoginDialog
from ui.window import Cotizador


def perform_login(parent=None):
    while True:
        dlg = LoginDialog(parent)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return None
        user = dlg.user
        if user.get("must_change_password"):
            while True:
                pwd_dlg = ChangePasswordDialog(parent, force=True)
                if pwd_dlg.exec() == QDialog.DialogCode.Accepted:
                    try:
                        change_password(user["id"], pwd_dlg.password)
                        user = get_user(user["id"])
                        break
                    except ValueError as err:
                        QMessageBox.warning(parent, "Contraseña inválida", str(err))
                else:
                    QMessageBox.warning(parent, "Contraseña requerida", "Debes establecer una contraseña nueva para continuar.")
            return user
        return user


if __name__ == "__main__":
    app = QApplication(sys.argv)
    try:
        ensure_schema()
    except DatabaseInitializationError as exc:
        QMessageBox.critical(None, "Error de base de datos", str(exc))
        sys.exit(1)
    except Exception as exc:
        QMessageBox.critical(None, "Error de inicialización", str(exc))
        sys.exit(1)

    user = perform_login()
    if not user:
        sys.exit(0)
    session.set_current_user(user)

    def relogin(parent):
        session.set_current_user(None)
        new_user = perform_login(parent)
        if not new_user:
            QMessageBox.information(parent, "Sesión cerrada", "La aplicación se cerrará.")
            QApplication.instance().quit()
            return None
        session.set_current_user(new_user)
        return new_user

    window = Cotizador(current_user=user, login_callback=relogin)
    window.show()
    sys.exit(app.exec())
