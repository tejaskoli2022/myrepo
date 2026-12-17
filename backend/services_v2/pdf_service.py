"""Generate privacy-safe PDF receipts, complaint history exports, and QR codes."""

from __future__ import annotations

import io
from datetime import datetime
from typing import Any

import qrcode
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Image as RLImage, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def generate_qr_png_bytes(tracking_url: str) -> bytes:
    qr = qrcode.QRCode(version=1, box_size=6, border=2)
    qr.add_data(tracking_url)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#0F2747", back_color="white")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def generate_complaint_pdf(complaint_data: dict[str, Any], tracking_url: str) -> bytes:
    """Create a downloadable PDF receipt and status history report without exposing private PII."""
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, rightMargin=18 * mm, leftMargin=18 * mm, topMargin=16 * mm, bottomMargin=16 * mm)
    styles = getSampleStyleSheet()
    elements: list[Any] = []

    elements.append(Paragraph("<b>CivicFlow — AI-Powered Public Grievance Management</b>", styles["Title"]))
    elements.append(Paragraph("Official Academic Demonstrator Grievance Receipt & Status Record", styles["Normal"]))
    elements.append(Spacer(1, 8))

    qr_bytes = generate_qr_png_bytes(tracking_url)
    qr_img = RLImage(io.BytesIO(qr_bytes), width=26 * mm, height=26 * mm)

    summary_rows = [
        ["Reference ID", str(complaint_data.get("complaint_id", ""))],
        ["Current Status", str(complaint_data.get("status", ""))],
        ["Department", str(complaint_data.get("assigned_department") or "Pending Manual Verification")],
        ["Priority", str(complaint_data.get("priority", "Medium"))],
        ["Area / Ward", str(complaint_data.get("area_or_ward") or "Not specified")],
        ["Submitted At", str(complaint_data.get("created_at", ""))],
        ["Service Deadline", str(complaint_data.get("sla_deadline") or "Pending assignment")],
    ]
    tbl = Table(summary_rows, colWidths=[45 * mm, 92 * mm])
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F1F5F9")),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor("#0F172A")),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )

    header_row = Table([[tbl, qr_img]], colWidths=[140 * mm, 32 * mm])
    header_row.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP")]))
    elements.append(header_row)
    elements.append(Spacer(1, 10))

    elements.append(Paragraph("<b>Sanitized Grievance Description</b>", styles["Heading3"]))
    elements.append(Paragraph(str(complaint_data.get("complaint_text", "")), styles["Normal"]))
    elements.append(Spacer(1, 10))

    history = complaint_data.get("status_history", [])
    if history:
        elements.append(Paragraph("<b>Status Timeline</b>", styles["Heading3"]))
        hist_rows = [["State", "Timestamp", "Note"]]
        for h in history:
            ts = h.get("created_at", "")
            if isinstance(ts, datetime):
                ts = ts.isoformat()
            hist_rows.append([str(h.get("new_status", "")), str(ts)[:19], str(h.get("note") or "")[:90]])
        htbl = Table(hist_rows, colWidths=[30 * mm, 42 * mm, 100 * mm])
        htbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F2747")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                    ("LEFTPADDING", (0, 0), (-1, -1), 5),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        elements.append(htbl)
        elements.append(Spacer(1, 10))

    elements.append(
        Paragraph(
            "<i>Academic Demonstration Notice: CivicFlow is a standalone academic prototype of the Public Grievance "
            "Auto-Routing System (Team 11) and is not affiliated with an official government authority.</i>",
            styles["Normal"],
        )
    )

    doc.build(elements)
    return buf.getvalue()
