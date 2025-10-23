# ui/window.py
from typing import Dict, Any

from PyQt6.QtWidgets import (
    QWidget,
    QLabel,
    QPushButton,
    QHBoxLayout,
    QVBoxLayout,
    QFrame,
    QToolButton,
    QStackedWidget,
    QButtonGroup,
    QApplication,
)
from PyQt6.QtCore import Qt, QPropertyAnimation

from core.pricing import refresh_config
from core import session

SIDEBAR_EXPANDED = 240
ANIM_MS = 200

# Importar implementaciones pequeñas desde módulos dedicados
from .sections import LockableSection
from .company_page import CompanyPage
from .sales_page import SalesPage
from .calendar_page import CalendarPage
from .clients_page import ClientsPage
from .inventory_page import InventoryPage
from .favor_page import FavorPage
from .dashboard_page import DashboardPage
from .roles_page import RolesPage


# ---------- Ventana principal ----------
class Cotizador(QWidget):
    def __init__(self, current_user: Dict[str, Any], login_callback):
        super().__init__()
        self.current_user = current_user
        self.login_callback = login_callback
        self.permission_map: Dict[str, tuple[QPushButton, int]] = {}
        self.setWindowTitle("Cotizador • Hielo Husky")
        self.setMinimumWidth(900)
        self._build_ui()
        self._apply_permissions()
        self._update_user_panel()

    def _build_ui(self):
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ===== Sidebar (menú) =====
        self.sidebar = QFrame()
        self.sidebar.setStyleSheet("background:#f6f7f9;border-right:1px solid #e2e5ea;")
        self.sidebar.setMinimumWidth(0)
        self.sidebar.setMaximumWidth(0)
        sb = QVBoxLayout(self.sidebar)
        sb.setContentsMargins(16, 16, 16, 16)
        sb.setSpacing(10)
        sb.addWidget(QLabel("<b>Menú</b>"))

        # Botón hamburguesa en la barra superior (se crea más abajo)
        root.addWidget(self.sidebar)

        # Menú: botones checkables que cambian la vista central
        self.btn_group = QButtonGroup(self)
        self.btn_group.setExclusive(True)

        def add_menu_button(text: str, index: int, enabled: bool = True):
            b = QPushButton(text)
            b.setCheckable(True)
            b.setEnabled(enabled)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setStyleSheet(
                """
                QPushButton {
                    padding:8px 10px; text-align:left; border-radius:10px;
                }
                QPushButton:checked {
                    background:#e9eefb;
                }
            """
            )
            self.btn_group.addButton(b, index)
            sb.addWidget(b)
            return b

        # Los índices corresponden a páginas del QStackedWidget
        self.btn_menu_cot = add_menu_button("Cotizador", 0, True)
        self.btn_menu_dashboard = add_menu_button("Dashboard", 1, True)
        self.btn_menu_sales = add_menu_button("Ventas", 2, True)
        self.btn_menu_calendar = add_menu_button("Calendario", 3, True)
        self.btn_menu_clients = add_menu_button("Clientes", 4, True)
        self.btn_menu_haf = add_menu_button("HaF", 5, True)
        self.btn_menu_inventory = add_menu_button("Inventario", 6, True)
        self.btn_menu_prec = add_menu_button("Precios", 7, True)
        self.btn_menu_company = add_menu_button("Empresa", 8, True)
        self.btn_menu_roles = add_menu_button("Roles", 9, True)
        self.btn_menu_accounts = add_menu_button("Cuentas", 10, True)
        self.btn_menu_roles = add_menu_button("Roles", 9, True)

        self.permission_map = {
            "can_cotizador": (self.btn_menu_cot, 0),
            "can_dashboard": (self.btn_menu_dashboard, 1),
            "can_sales": (self.btn_menu_sales, 2),
            "can_calendar": (self.btn_menu_calendar, 3),
            "can_clients": (self.btn_menu_clients, 4),
            "can_haf": (self.btn_menu_haf, 5),
            "can_inventory": (self.btn_menu_inventory, 6),
            "can_prices": (self.btn_menu_prec, 7),
            "can_company": (self.btn_menu_company, 8),
            "can_roles": (self.btn_menu_roles, 9),
            "can_accounts": (self.btn_menu_accounts, 10),
        }

        sb.addStretch(1)

        # ===== Contenido principal =====
        self.main = QWidget()
        root.addWidget(self.main, 1)
        mv = QVBoxLayout(self.main)
        mv.setContentsMargins(16, 16, 16, 16)
        mv.setSpacing(12)

        # Topbar con hamburguesa + título
        topbar = QHBoxLayout()
        self.btn_toggle = QToolButton()
        self.btn_toggle.setText("☰")
        self.btn_toggle.setToolTip("Alternar barra lateral")
        self.btn_toggle.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_toggle.clicked.connect(self._toggle_sidebar)
        topbar.addWidget(self.btn_toggle, 0, Qt.AlignmentFlag.AlignLeft)
        topbar.addWidget(QLabel("<h2 style='margin:0'>Hielo Husky — Cotizador</h2>"))
        topbar.addStretch(1)
        mv.addLayout(topbar)

        # Stacked pages (sin tabs visibles)
        self.stack = QStackedWidget()
        mv.addWidget(self.stack, 1)

        # Página 0: Cotizador (delegada a módulo)
        from .cotizador_page import CotizadorPage

        self.cotizador_page = CotizadorPage()
        self.cotizador_page.quote_saved.connect(self._on_quote_saved)
        self.stack.addWidget(self.cotizador_page)

        # Página 1: Dashboard
        self.dashboard_page = DashboardPage()
        self.stack.addWidget(self.dashboard_page)

        # Página 2: Ventas
        self.sales_page = SalesPage()
        self.sales_page.sale_saved.connect(self._on_sale_saved)
        self.stack.addWidget(self.sales_page)

        # Página 3: Calendario de entregas
        self.calendar_page = CalendarPage()
        self.stack.addWidget(self.calendar_page)

        # Página 4: Clientes
        self.clients_page = ClientsPage()
        self.clients_page.client_saved.connect(self._on_client_saved)
        self.stack.addWidget(self.clients_page)

        # Página 5: HaF
        self.favor_page = FavorPage()
        self.favor_page.balance_changed.connect(lambda: self.dashboard_page.refresh())
        self.stack.addWidget(self.favor_page)

        # Página 6: Inventario
        self.inventory_page = InventoryPage()
        self.inventory_page.products_changed.connect(self._reload_products_into_combo)
        self.inventory_page.movement_recorded.connect(lambda _: self.dashboard_page.refresh())
        self.stack.addWidget(self.inventory_page)

        # Página 7: Precios (bloqueada con candado) — usar PricingEditor
        from .pricing_editor import PricingEditor

        precios_widget = PricingEditor()
        precios_widget.saved.connect(self._on_pricing_saved)
        precios_section = LockableSection("Precios", lambda layout: layout.addWidget(precios_widget))
        wrap = QWidget()
        wlay = QVBoxLayout(wrap)
        wlay.setContentsMargins(0, 0, 0, 0)
        wlay.addWidget(precios_section)
        self.stack.addWidget(wrap)

        # Página 8: Datos de empresa
        self.company_page = CompanyPage()
        self.company_page.saved.connect(self._on_company_saved)
        self.stack.addWidget(self.company_page)

        # Página 9: Roles
        from .roles_page import RolesPage
        self.roles_page = RolesPage()
        self.stack.addWidget(self.roles_page)

        # Página 10: Cuentas
        from .accounts_page import AccountsPage
        self.accounts_page = AccountsPage()
        self.stack.addWidget(self.accounts_page)

        # Página 9: Roles
        from .roles_page import RolesPage
        self.roles_page = RolesPage()
        self.stack.addWidget(self.roles_page)

        # Página 10: Cuentas
        from .accounts_page import AccountsPage
        self.accounts_page = AccountsPage()
        self.stack.addWidget(self.accounts_page)

        # Conectar menú → stack
        self.btn_group.idClicked.connect(self.stack.setCurrentIndex)

        # Panel inferior con info de usuario
        self.user_panel = QFrame()
        self.user_panel.setStyleSheet("background:#fff;border:1px solid #e0e0e0;border-radius:8px;")
        up_layout = QVBoxLayout(self.user_panel)
        up_layout.setContentsMargins(8, 8, 8, 8)
        up_layout.setSpacing(4)

        self.lbl_user_name = QLabel("")
        self.lbl_user_name.setStyleSheet("font-weight:bold;")
        up_layout.addWidget(self.lbl_user_name)

        self.lbl_user_role = QLabel("")
        self.lbl_user_role.setStyleSheet("color:#666;font-size:11px;")
        up_layout.addWidget(self.lbl_user_role)

        self.btn_logout = QPushButton("Cerrar sesión")
        self.btn_logout.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_logout.clicked.connect(self._handle_logout)
        up_layout.addWidget(self.btn_logout)

        sb.addWidget(self.user_panel)

        self._refresh()

    # Helpers delegados: recargar productos (cotizador y pricing_editor usan esto)
    def _reload_products_into_combo(self):
        if hasattr(self, "cotizador_page"):
            self.cotizador_page.reload_products_into_combo()
        if hasattr(self, "sales_page"):
            self.sales_page.reload_products_into_combo()
        if hasattr(self, "inventory_page"):
            self.inventory_page.reload_products()

    def _on_pricing_saved(self):
        """Callback ejecutado cuando PricingEditor emite saved."""
        refresh_config()
        self._reload_products_into_combo()
        if hasattr(self, "cotizador_page"):
            self.cotizador_page._refresh()
        if hasattr(self, "sales_page"):
            self.sales_page._refresh()
        if hasattr(self, "calendar_page"):
            self.calendar_page.refresh()

    # La edición de precios ahora está en `ui.pricing_editor.PricingEditor`.

    # ---- Utilidades UI ----
    def _toggle_sidebar(self):
        current = self.sidebar.maximumWidth()
        target = SIDEBAR_EXPANDED if current == 0 else 0
        anim = QPropertyAnimation(self.sidebar, b"maximumWidth", self)
        anim.setDuration(ANIM_MS)
        anim.setStartValue(current)
        anim.setEndValue(target)
        anim.start()
        self._anim = anim  # evitar GC

    # Delegación a CotizadorPage
    def _show_status(self, html: str):
        return self.cotizador_page._show_status(html)

    def _refresh(self):
        result = self.cotizador_page._refresh()
        if hasattr(self, "sales_page"):
            self.sales_page._refresh()
        if hasattr(self, "calendar_page"):
            self.calendar_page.refresh()
        if hasattr(self, "favor_page"):
            self.favor_page.reload_data()
        if hasattr(self, "dashboard_page"):
            self.dashboard_page.refresh()
        return result

    def _generate_quote_pdf(self):
        return self.cotizador_page._generate_quote_pdf()

    def _limpiar(self):
        return self.cotizador_page._limpiar()

    def _on_company_saved(self):
        self.cotizador_page.reload_company_info()
        if hasattr(self, "sales_page"):
            self.sales_page.reload_company_info()
        if hasattr(self, "calendar_page"):
            self.calendar_page.refresh()

    def _update_user_panel(self) -> None:
        name = self.current_user.get("name", "Usuario")
        role = self.current_user.get("role", {}).get("name") if self.current_user.get("role") else "Sin rol"
        self.lbl_user_name.setText(name)
        self.lbl_user_role.setText(f"Rol: {role}")

    def _apply_permissions(self) -> None:
        perms = self.current_user.get("permissions", {})
        first_index = None
        for key, (button, index) in self.permission_map.items():
            allowed = perms.get(key, False)
            button.setVisible(allowed)
            button.setEnabled(allowed)
            if not allowed and button.isChecked():
                button.setChecked(False)
            widget = self.stack.widget(index)
            widget.setVisible(allowed)
            if allowed and first_index is None:
                first_index = index
        if first_index is not None:
            btn = self.btn_group.button(first_index)
            if btn:
                btn.setChecked(True)
            self.stack.setCurrentIndex(first_index)
        else:
            self.stack.setCurrentIndex(0)

    def _on_quote_saved(self, quote: dict):
        if hasattr(self, "sales_page"):
            self.sales_page.on_quote_saved(quote)
        if hasattr(self, "calendar_page"):
            self.calendar_page.refresh()
        if hasattr(self, "favor_page"):
            self.favor_page.reload_data()
        if hasattr(self, "dashboard_page"):
            self.dashboard_page.refresh()

    def _on_sale_saved(self, sale: dict):
        if hasattr(self, "cotizador_page"):
            self.cotizador_page._load_quotes_list(select_id=sale.get("quote_id"))
        if hasattr(self, "sales_page"):
            self.sales_page.refresh_clients(select_id=sale.get("client_id"))
        if hasattr(self, "calendar_page"):
            self.calendar_page.on_sale_saved(sale)
        if hasattr(self, "favor_page"):
            self.favor_page.reload_data()
        if hasattr(self, "dashboard_page"):
            self.dashboard_page.refresh()

    def _on_client_saved(self, client: dict):
        client_id = client.get("id")
        if hasattr(self, "cotizador_page"):
            self.cotizador_page.refresh_clients(select_id=client_id)
        if hasattr(self, "sales_page"):
            self.sales_page.refresh_clients(select_id=client_id)
        if hasattr(self, "calendar_page"):
            self.calendar_page.refresh()

    def _handle_logout(self) -> None:
        new_user = self.login_callback(self)
        if not new_user:
            return
        self.current_user = new_user
        session.set_current_user(new_user)
        self._apply_permissions()
        self._update_user_panel()
        self._refresh()
        if hasattr(self, "favor_page"):
            self.favor_page.reload_data()
        if hasattr(self, "dashboard_page"):
            self.dashboard_page.refresh()
