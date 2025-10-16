# core/metrics.py
from __future__ import annotations

from collections import defaultdict
from datetime import datetime, date, time, timedelta
from typing import Any, Dict, List, Tuple

from core.records import get_sales, get_clients
from core.inventory import get_movements
from core.favor import clients_with_favor


# ---------------------------- helpers ---------------------------------
def _parse_datetime(value: Any) -> datetime | None:
    if not value:
        return None
    if isinstance(value, datetime):
        return value
    try:
        return datetime.fromisoformat(str(value))
    except ValueError:
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y/%m/%d %H:%M:%S"):
            try:
                return datetime.strptime(str(value), fmt)
            except ValueError:
                continue
    return None


def _parse_date(value: Any) -> date | None:
    if not value:
        return None
    if isinstance(value, date):
        return value
    for fmt in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(str(value), fmt).date()
        except ValueError:
            continue
    dt = _parse_datetime(value)
    return dt.date() if dt else None


def _safe_float(value: Any, default: float | None = 0.0) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _daterange(start: date, end: date) -> List[date]:
    days = (end - start).days + 1
    if days <= 0:
        return [end]
    return [start + timedelta(days=i) for i in range(days)]


def _delivery_datetime(sale: Dict[str, Any]) -> datetime | None:
    d = _parse_date(sale.get("delivery_date"))
    if not d:
        return None
    t = sale.get("delivery_time")
    if isinstance(t, time):
        tm = t
    else:
        try:
            tm = datetime.strptime(str(t), "%H:%M").time() if t else time(0, 0)
        except ValueError:
            tm = time(0, 0)
    return datetime.combine(d, tm)


# --------------------------- computations ------------------------------
def compute_dashboard_metrics(reference: datetime | None = None) -> Dict[str, Any]:
    now = reference or datetime.now()
    today = now.date()
    start_week = today - timedelta(days=today.weekday())
    start_month = today.replace(day=1)

    sales = get_sales()
    clients = get_clients()
    inventory = get_movements()

    # Maps and accumulators
    total_sales_all = 0.0
    total_sales_day = 0.0
    total_sales_week = 0.0
    total_sales_month = 0.0

    sales_by_client: Dict[str, List[datetime]] = defaultdict(list)
    unique_clients: set[str] = set()

    product_counts: Dict[str, float] = defaultdict(float)
    product_labels: Dict[str, str] = {}

    zone_totals: Dict[str, float] = defaultdict(float)

    delivered = pending = cancelled = 0
    total_distance = 0.0
    distance_count = 0
    shipping_total = 0.0
    shipping_count = 0

    evolution_map: Dict[date, float] = defaultdict(float)

    clients_by_id = {c.get("id"): c for c in clients}

    for sale in sales:
        created_dt = _parse_datetime(sale.get("created_at")) or now
        created_day = created_dt.date()
        total_val = _safe_float(sale.get("total"))

        total_sales_all += total_val
        if created_day == today:
            total_sales_day += total_val
        if created_day >= start_week:
            total_sales_week += total_val
        if created_day >= start_month:
            total_sales_month += total_val

        evolution_map[created_day] += total_val

        client_id = sale.get("client_id") or sale.get("client") or f"anon_{sale.get('id')}"
        unique_clients.add(str(client_id))
        sales_by_client[str(client_id)].append(created_dt)

        items = sale.get("items") or []
        for item in items:
            pid = str(item.get("product") or item.get("product_id") or "").strip()
            if not pid:
                continue
            qty = _safe_float(item.get("quantity"), 0.0)
            product_counts[pid] += qty
            if item.get("product"):
                product_labels[pid] = str(item.get("product"))

        zone = sale.get("colonia")
        if not zone:
            client_ref = clients_by_id.get(sale.get("client_id"))
            zone = (client_ref or {}).get("colonia") or "Sin zona"
        zone_totals[zone] += total_val

        status = str(sale.get("status") or "").lower()
        delivery_dt = _delivery_datetime(sale)
        if status == "cancelled":
            cancelled += 1
        elif delivery_dt and delivery_dt <= now:
            delivered += 1
        else:
            pending += 1

        dist = _safe_float(sale.get("distance_km"), None)
        if dist is not None and dist > 0:
            total_distance += dist
            distance_count += 1

        if sale.get("shipping_enabled"):
            shipping_total += _safe_float(sale.get("shipping_cost"))
            shipping_count += 1

    avg_sale_per_client = total_sales_all / len(unique_clients) if unique_clients else 0.0

    # Product stats: prefer known ids if available
    product_top_id: str | None = None
    product_top_qty = 0.0
    for pid, qty in product_counts.items():
        if qty > product_top_qty:
            product_top_qty = qty
            product_top_id = pid
    product_top_label = ""
    if product_top_id:
        product_top_label = product_labels.get(product_top_id, product_top_id)

    evolution_points = []
    if evolution_map:
        all_days = _daterange(min(evolution_map.keys()), today)
        for day in all_days[-30:]:  # limit to last 30 days
            evolution_points.append((day.isoformat(), evolution_map.get(day, 0.0)))

    zone_breakdown = sorted(
        ((zone, total) for zone, total in zone_totals.items()),
        key=lambda x: x[1],
        reverse=True,
    )[:10]

    # Clients metrics
    new_clients_month = 0
    favor_clients = 0
    favor_client_ids = set(clients_with_favor())

    for client in clients:
        created = _parse_datetime(client.get("created_at"))
        if created and created.date() >= start_month:
            new_clients_month += 1
        if client.get("permitido_favor") or (client.get("id") in favor_client_ids):
            favor_clients += 1

    cutoff_week = now - timedelta(days=7)
    cutoff_month = now - timedelta(days=30)
    frequent_week = sum(
        1
        for dates in sales_by_client.values()
        if sum(1 for dt in dates if dt >= cutoff_week) >= 2
    )
    frequent_month = sum(
        1
        for dates in sales_by_client.values()
        if sum(1 for dt in dates if dt >= cutoff_month) >= 2
    )

    # Inventory costs
    income_period = total_sales_month
    total_costs = 0.0
    for move in inventory:
        if move.get("kind") != "entry":
            continue
        created = _parse_datetime(move.get("created_at"))
        if created and created.date() >= start_month:
            unit_cost = _safe_float(move.get("unit_cost"), None)
            if unit_cost is None:
                continue
            qty = _safe_float(move.get("quantity"), 0.0)
            total_costs += unit_cost * qty

    margin_pct = 0.0
    if income_period > 0:
        margin_pct = max(0.0, (income_period - total_costs) / income_period * 100)

    avg_distance = total_distance / distance_count if distance_count else 0.0
    avg_shipping = shipping_total / shipping_count if shipping_count else 0.0

    metrics: Dict[str, Any] = {
        "ventas": {
            "total_dia": total_sales_day,
            "total_semana": total_sales_week,
            "total_mes": total_sales_month,
            "promedio_cliente": avg_sale_per_client,
            "producto_top": product_top_label,
            "zona_totales": zone_breakdown,
            "evolucion": evolution_points,
        },
        "entregas": {
            "entregadas": delivered,
            "pendientes": pending,
            "canceladas": cancelled,
            "distancia_promedio": avg_distance,
        },
        "clientes": {
            "nuevos_mes": new_clients_month,
            "frecuentes_semana": frequent_week,
            "frecuentes_mes": frequent_month,
            "favor_count": favor_clients,
        },
        "finanzas": {
            "ingresos_periodo": income_period,
            "costos_periodo": total_costs,
            "margen_pct": margin_pct,
            "ingresos_totales": total_sales_all,
        },
        "logistica": {
            "km_promedio": avg_distance,
            "envio_promedio": avg_shipping,
            "entregas_por_conductor": "No disponible en los datos actuales",
        },
    }
    return metrics
