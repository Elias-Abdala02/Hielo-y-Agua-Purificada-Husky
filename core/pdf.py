from __future__ import annotations

import io
import html
from typing import List, Optional, Sequence, Tuple, Dict, Any

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    Image,
)


def _format_currency(value: float) -> str:
    return f"$ {value:,.2f}"


def render_quote_pdf(
    file_path: str,
    *,
    company: Dict[str, Any],
    meta_rows: Sequence[Tuple[str, str]],
    items: Sequence[Dict[str, Any]],
    totals: Dict[str, Any],
    qr_png: Optional[bytes] = None,
    qr_caption: Optional[str] = None,
    qr_hint: Optional[str] = None,
) -> None:
    doc = SimpleDocTemplate(
        file_path,
        pagesize=LETTER,
        leftMargin=0.75 * inch,
        rightMargin=0.75 * inch,
        topMargin=0.85 * inch,
        bottomMargin=0.85 * inch,
    )

    styles = getSampleStyleSheet()
    styles.add(
        ParagraphStyle(
            "CompanyName",
            parent=styles["Normal"],
            fontName="Helvetica-Bold",
            fontSize=20,
            leading=24,
            spaceAfter=4,
        )
    )
    styles.add(
        ParagraphStyle(
            "CompanyLine",
            parent=styles["Normal"],
            fontSize=10,
            leading=12,
        )
    )
    styles.add(
        ParagraphStyle(
            "CompanyNotes",
            parent=styles["Normal"],
            fontSize=9,
            leading=11,
            textColor=colors.black,
        )
    )
    styles.add(
        ParagraphStyle(
            "MetaLabel",
            parent=styles["Normal"],
            fontName="Helvetica-Bold",
            fontSize=9.5,
            leading=11,
        )
    )
    styles.add(
        ParagraphStyle(
            "MetaValue",
            parent=styles["Normal"],
            fontSize=9.5,
            leading=11,
            alignment=TA_RIGHT,
        )
    )
    styles.add(
        ParagraphStyle(
            "SectionTitle",
            parent=styles["Normal"],
            fontName="Helvetica-Bold",
            fontSize=12.5,
            leading=16,
            spaceBefore=6,
            spaceAfter=8,
        )
    )
    styles.add(
        ParagraphStyle(
            "TableHeader",
            parent=styles["Normal"],
            fontName="Helvetica-Bold",
            fontSize=9.5,
            leading=11,
            alignment=TA_LEFT,
        )
    )
    styles.add(
        ParagraphStyle(
            "TableCell",
            parent=styles["Normal"],
            fontSize=10,
            leading=12,
        )
    )
    styles.add(
        ParagraphStyle(
            "TableCellRight",
            parent=styles["Normal"],
            fontSize=10,
            leading=12,
            alignment=TA_RIGHT,
        )
    )
    styles.add(
        ParagraphStyle(
            "QRCaption",
            parent=styles["Normal"],
            fontName="Helvetica-Bold",
            fontSize=9.5,
            leading=11,
            alignment=TA_CENTER,
            spaceBefore=8,
            spaceAfter=4,
            textTransform="uppercase",
        )
    )
    styles.add(
        ParagraphStyle(
            "QRHint",
            parent=styles["Normal"],
            fontSize=9,
            leading=11,
            alignment=TA_CENTER,
        )
    )

    story: List[Any] = []

    company_lines: List[Any] = []
    name = company.get("name") or ""
    if name:
        company_lines.append(Paragraph(html.escape(name), styles["CompanyName"]))

    for line in company.get("address_lines", []):
        if line:
            company_lines.append(Paragraph(html.escape(str(line)), styles["CompanyLine"]))

    phones = company.get("phones", [])
    if phones:
        phone_line = " · ".join(html.escape(str(p)) for p in phones if p)
        if phone_line:
            company_lines.append(Paragraph(phone_line, styles["CompanyLine"]))

    emails = company.get("emails", [])
    if emails:
        email_line = " · ".join(html.escape(str(e)) for e in emails if e)
        if email_line:
            company_lines.append(Paragraph(email_line, styles["CompanyLine"]))

    for label, value in company.get("custom_fields", []):
        text_parts = []
        if label:
            text_parts.append(f"<b>{html.escape(str(label))}:</b>")
        if value:
            text_parts.append(html.escape(str(value)))
        if text_parts:
            company_lines.append(Paragraph(" ".join(text_parts), styles["CompanyLine"]))

    notes = company.get("notes") or ""
    if notes:
        company_lines.append(Paragraph(html.escape(notes), styles["CompanyNotes"]))

    if not company_lines:
        company_lines.append(Paragraph("Cotización", styles["CompanyName"]))
    company_block: List[Any] = company_lines

    meta_data = []
    for label, value in meta_rows:
        if value is None:
            continue
        value_html = "<br/>".join(html.escape(part.strip()) for part in str(value).splitlines() if part.strip())
        if not value_html:
            continue
        meta_data.append(
            [
                Paragraph(html.escape(label), styles["MetaLabel"]),
                Paragraph(value_html, styles["MetaValue"]),
            ]
        )
    if not meta_data:
        meta_data.append(
            [
                Paragraph("Cotización #", styles["MetaLabel"]),
                Paragraph("-", styles["MetaValue"]),
            ]
        )
    meta_table = Table(
        meta_data,
        colWidths=[doc.width * 0.35, doc.width * 0.65],
        hAlign="LEFT",
    )
    meta_table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
            ]
        )
    )

    if company_block:
        story.extend(company_block)
    if meta_data:
        story.append(Spacer(0, 8))
        story.append(meta_table)
    story.append(Spacer(0, 16))

    story.append(Paragraph("Detalle del pedido", styles["SectionTitle"]))

    item_data: List[List[Any]] = [
        [
            Paragraph("Producto", styles["TableHeader"]),
            Paragraph("Cantidad", styles["TableHeader"]),
            Paragraph("Precio unitario", styles["TableHeader"]),
            Paragraph("Subtotal", styles["TableHeader"]),
        ]
    ]
    for item in items:
        item_data.append(
            [
                Paragraph(html.escape(str(item.get("product", ""))), styles["TableCell"]),
                Paragraph(f"{int(item.get('quantity', 0))}", styles["TableCellRight"]),
                Paragraph(_format_currency(float(item.get("unit_price", 0.0))), styles["TableCellRight"]),
                Paragraph(_format_currency(float(item.get("line_total", 0.0))), styles["TableCellRight"]),
            ]
        )

    item_table = Table(
        item_data,
        colWidths=[doc.width * 0.46, doc.width * 0.14, doc.width * 0.20, doc.width * 0.20],
        repeatRows=1,
    )
    item_table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("LINEBELOW", (0, 0), (-1, 0), 1, colors.black),
                ("LINEABOVE", (0, -1), (-1, -1), 1, colors.black),
            ]
        )
    )
    story.append(item_table)

    story.append(Spacer(0, 18))

    summary_rows: List[List[Paragraph]] = []
    summary_rows.append(
        [
            Paragraph("Subtotal", styles["TableCell"]),
            Paragraph(_format_currency(float(totals.get("subtotal", 0.0))), styles["TableCellRight"]),
        ]
    )
    shipping_value = totals.get("shipping")
    if shipping_value is not None:
        summary_rows.append(
            [
                Paragraph("Envío", styles["TableCell"]),
                Paragraph(_format_currency(float(shipping_value)), styles["TableCellRight"]),
            ]
        )
    summary_rows.append(
        [
            Paragraph("Total", styles["TableCell"]),
            Paragraph(_format_currency(float(totals.get("total", 0.0))), styles["TableCellRight"]),
        ]
    )

    summary_table = Table(
        summary_rows,
        colWidths=[doc.width * 0.55, doc.width * 0.45],
        hAlign="RIGHT",
    )
    summary_table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -2), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -2), 4),
                ("TOPPADDING", (0, -1), (-1, -1), 6),
                ("BOTTOMPADDING", (0, -1), (-1, -1), 6),
                ("LINEABOVE", (0, -1), (-1, -1), 1, colors.black),
            ]
        )
    )
    story.append(summary_table)

    if qr_png:
        story.append(Spacer(0, 24))
        story.append(Paragraph(qr_caption or "Ubicación", styles["QRCaption"]))
        qr_buffer = io.BytesIO(qr_png)
        qr_buffer.seek(0)
        qr_image = Image(qr_buffer, width=2.3 * inch, height=2.3 * inch)
        qr_image._qr_buffer = qr_buffer  # type: ignore[attr-defined]
        qr_image.hAlign = "CENTER"
        story.append(qr_image)
        if qr_hint:
            hint_html = "<br/>".join(html.escape(part.strip()) for part in qr_hint.splitlines() if part.strip())
            if hint_html:
                story.append(Paragraph(hint_html, styles["QRHint"]))

    doc.build(story)
