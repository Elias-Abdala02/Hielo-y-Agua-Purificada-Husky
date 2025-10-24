from __future__ import annotations

from collections import defaultdict
from datetime import datetime, date, timedelta
from typing import Any, Dict, List, Tuple

from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from .db import session_scope
from .models import Client, InventoryEntry, Sale, SaleItem


# ---------------------------- helpers ---------------------------------
def _daterange(start: date, end: date) -> List[date]:
    days = (end - start).days + 1
    if days <= 0:
        return [end]
    return [start + timedelta(days=i) for i in range(days)]


# --------------------------- computations ------------------------------
def compute_dashboard_metrics(reference: datetime | None = None) -> Dict[str, Any]:
    now = reference or datetime.utcnow()
    today = now.date()
    start_week = today - timedelta(days=today.weekday())
    start_month = today.replace(day=1)

    with session_scope() as session:
        sales = session.scalars(
            select(Sale)
            .options(selectinload(Sale.items), selectinload(Sale.client))
        ).all()
        clients = session.scalars(select(Client)).all()
        inventory = session.scalars(select(InventoryEntry)).all()

    total_sales_all = total_sales_day = total_sales_week = total_sales_month = 0.0

    sales_by_client: Dict[str, List[datetime]] = defaultdict(list)
    unique_clients: set[str] = set()

    product_counts: Dict[str, float] = defaultdict(float)
    product_labels: Dict[str, str] = {}

    zone_totals: Dict[str, float] = defaultdict(float)

    delivered = pending = cancelled = 0
    total_distance = shipping_total = 0.0
    distance_count = shipping_count = 0

    evolution_map: Dict[date, float] = defaultdict(float)

    clients_by_id = {c.id: c for c in clients}

    for sale in sales:
        created_dt = sale.created_at or now
        created_day = created_dt.date()
        total_val = float(sale.total or 0.0)

        total_sales_all += total_val
        if created_day == today:
            total_sales_day += total_val
        if created_day >= start_week:
            total_sales_week += total_val
        if created_day >= start_month:
            total_sales_month += total_val

        evolution_map[created_day] += total_val

        client_id = sale.client_id or f"anon_{sale.id}"
        unique_clients.add(str(client_id))
        sales_by_client[str(client_id)].append(created_dt)

        for item in sale.items:
            pid = (item.product or '').strip()
            if not pid:
                continue
            qty = float(item.quantity or 0)
            product_counts[pid] += qty
            product_labels[pid] = item.product

        client_ref = clients_by_id.get(sale.client_id)
        zone = ""
        if client_ref and client_ref.colonia:
            zone = (client_ref.colonia or "").strip()
        elif sale.address_input:
            zone = sale.address_input.strip()
        elif sale.url:
            zone = sale.url.strip()
        if not zone:
            zone = "Sin zona"
        zone_totals[zone or 'Sin zona'] += total_val

        status = (sale.status or '').lower()
        delivery_date = sale.delivery_date
        if status == 'cancelled':
            cancelled += 1
        elif delivery_date and delivery_date <= today:
            delivered += 1
        else:
            pending += 1

        if sale.distance_km:
            total_distance += float(sale.distance_km)
            distance_count += 1

        if sale.shipping_enabled and sale.shipping_cost:
            shipping_total += float(sale.shipping_cost)
            shipping_count += 1

    avg_sale_per_client = total_sales_all / len(unique_clients) if unique_clients else 0.0

    product_top_id = None
    product_top_qty = 0.0
    for pid, qty in product_counts.items():
        if qty > product_top_qty:
            product_top_qty = qty
            product_top_id = pid
    product_top_label = product_labels.get(product_top_id, product_top_id or '') if product_top_id else ''

    evolution_points = []
    if evolution_map:
        all_days = _daterange(min(evolution_map.keys()), today)
        for day in all_days[-30:]:
            evolution_points.append((day.isoformat(), evolution_map.get(day, 0.0)))

    zone_breakdown = sorted(
        ((zone, total) for zone, total in zone_totals.items()),
        key=lambda x: x[1],
        reverse=True,
    )[:10]

    new_clients_month = sum(1 for c in clients if c.created_at and c.created_at.date() >= start_month)
    favor_clients = sum(1 for c in clients if c.permitido_favor)

    cutoff_week = now - timedelta(days=7)
    cutoff_month = now - timedelta(days=30)
    frequent_week = sum(
        1 for dates in sales_by_client.values() if sum(1 for dt in dates if dt >= cutoff_week) >= 2
    )
    frequent_month = sum(
        1 for dates in sales_by_client.values() if sum(1 for dt in dates if dt >= cutoff_month) >= 2
    )

    income_period = total_sales_month
    total_costs = 0.0
    for entry in inventory:
        if entry.kind == 'entry' and entry.unit_cost is not None:
            total_costs += float(entry.unit_cost) * float(entry.quantity or 0)

    margin_pct = ((income_period - total_costs) / income_period * 100) if income_period > 0 else 0.0

    avg_distance = total_distance / distance_count if distance_count else 0.0
    avg_shipping = shipping_total / shipping_count if shipping_count else 0.0

    return {
        "ventas": {
            "total_dia": total_sales_all,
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
