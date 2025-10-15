# ui/window.py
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
)
from PyQt6.QtCore import Qt, QPropertyAnimation

from core.pricing import refresh_config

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


# ---------- Ventana principal ----------
class Cotizador(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Cotizador • Hielo Husky")
        self.setMinimumWidth(900)
        self._build_ui()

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
        self.btn_menu_prec = add_menu_button("Precios 🔒", 7, True)
        self.btn_menu_company = add_menu_button("Empresa", 8, True)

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

        # Conectar menú → stack
        self.btn_group.idClicked.connect(self.stack.setCurrentIndex)
        self.btn_menu_dashboard.setChecked(True)
        self.stack.setCurrentIndex(1)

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
        if hasattr(self, "favor_page"):
            self.favor_page.reload_data()
        if hasattr(self, "dashboard_page"):
            self.dashboard_page.refresh()
