"""
report_generator.py - Generate downloadable PDF and Excel reports.

PDF report  : Professional summary with document type, fields, validation.
Excel report: Structured spreadsheet with all session documents.
"""

import os
import json
from datetime import datetime
from typing import Dict, List, Optional

import pandas as pd

# ── Optional imports ───────────────────────────────────────────────────────
try:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib import colors
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import cm
    from reportlab.platypus import (
        SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
        HRFlowable, KeepTogether,
    )
    from reportlab.lib.enums import TA_CENTER, TA_LEFT
    REPORTLAB_OK = True
except ImportError:
    REPORTLAB_OK = False

try:
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    from openpyxl.utils import get_column_letter
    OPENPYXL_OK = True
except ImportError:
    OPENPYXL_OK = False


# ---------------------------------------------------------------------------
# PDF Report
# ---------------------------------------------------------------------------

def generate_pdf_report(
    doc_type: str,
    fields: Dict[str, Optional[str]],
    validation: Dict[str, str],
    ocr_text: str,
    output_path: str,
    summary_text: str = "",
    translated_fields: Optional[Dict] = None,
) -> str:
    """
    Generate a professional A4 PDF report.

    Returns the path to the saved PDF.
    """
    if not REPORTLAB_OK:
        return _fallback_txt_report(doc_type, fields, validation, ocr_text, output_path)

    doc = SimpleDocTemplate(
        output_path,
        pagesize=A4,
        rightMargin=2 * cm,
        leftMargin=2 * cm,
        topMargin=2 * cm,
        bottomMargin=2 * cm,
    )

    styles = getSampleStyleSheet()
    story = []

    # ── Header ─────────────────────────────────────────────────────────────
    title_style = ParagraphStyle(
        "KYCTitle",
        parent=styles["Title"],
        fontSize=20,
        textColor=colors.HexColor("#1a1a2e"),
        spaceAfter=4,
    )
    sub_style = ParagraphStyle(
        "KYCSub",
        parent=styles["Normal"],
        fontSize=10,
        textColor=colors.HexColor("#666666"),
        spaceAfter=2,
    )

    story.append(Paragraph("KYC Document Intelligence Report", title_style))
    story.append(Paragraph(
        f"Generated: {datetime.now().strftime('%d %B %Y, %H:%M:%S')}",
        sub_style,
    ))
    story.append(HRFlowable(width="100%", thickness=2, color=colors.HexColor("#1a1a2e")))
    story.append(Spacer(1, 0.4 * cm))

    # ── Document type badge ─────────────────────────────────────────────────
    doc_labels = {
        "aadhaar": "Aadhaar Card",
        "pan": "PAN Card",
        "passport": "Passport",
        "bank_statement": "Bank Statement",
        "unknown": "Unknown Document",
    }
    badge_data = [[f"Document Type: {doc_labels.get(doc_type, doc_type).upper()}"]]
    badge_table = Table(badge_data, colWidths=["100%"])
    badge_table.setStyle(TableStyle([
        ("BACKGROUND",   (0, 0), (-1, -1), colors.HexColor("#1a1a2e")),
        ("TEXTCOLOR",    (0, 0), (-1, -1), colors.white),
        ("FONTNAME",     (0, 0), (-1, -1), "Helvetica-Bold"),
        ("FONTSIZE",     (0, 0), (-1, -1), 12),
        ("ALIGN",        (0, 0), (-1, -1), "CENTER"),
        ("TOPPADDING",   (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING",(0, 0), (-1, -1), 8),
        ("ROUNDEDCORNERS", [6]),
    ]))
    story.append(badge_table)
    story.append(Spacer(1, 0.5 * cm))

    # ── AI Summary ─────────────────────────────────────────────────────────
    if summary_text:
        story.append(Paragraph("AI Summary", styles["Heading2"]))
        story.append(Paragraph(summary_text, styles["Normal"]))
        story.append(Spacer(1, 0.4 * cm))

    # ── Extracted Fields ───────────────────────────────────────────────────
    story.append(Paragraph("Extracted Fields", styles["Heading2"]))

    field_rows = [["Field", "Extracted Value", "Status"]]
    for field, value in fields.items():
        status = validation.get(field, "—")
        field_rows.append([field, str(value or "—"), status])

    field_table = Table(field_rows, colWidths=[5 * cm, 9 * cm, 3 * cm])
    field_table.setStyle(TableStyle([
        ("BACKGROUND",    (0, 0), (-1, 0),  colors.HexColor("#2d2d44")),
        ("TEXTCOLOR",     (0, 0), (-1, 0),  colors.white),
        ("FONTNAME",      (0, 0), (-1, 0),  "Helvetica-Bold"),
        ("FONTSIZE",      (0, 0), (-1, -1), 9),
        ("ALIGN",         (0, 0), (-1, -1), "LEFT"),
        ("ROWBACKGROUNDS",(0, 1), (-1, -1), [colors.HexColor("#f8f8f8"), colors.white]),
        ("GRID",          (0, 0), (-1, -1), 0.5, colors.HexColor("#dddddd")),
        ("TOPPADDING",    (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("LEFTPADDING",   (0, 0), (-1, -1), 8),
    ]))

    # Colour-code status column
    for i, (field, value) in enumerate(fields.items(), start=1):
        status = validation.get(field, "")
        if status == "Valid":
            field_table.setStyle(TableStyle([
                ("TEXTCOLOR", (2, i), (2, i), colors.HexColor("#2d6a4f")),
                ("FONTNAME",  (2, i), (2, i), "Helvetica-Bold"),
            ]))
        elif status == "Invalid":
            field_table.setStyle(TableStyle([
                ("TEXTCOLOR", (2, i), (2, i), colors.HexColor("#c0392b")),
                ("FONTNAME",  (2, i), (2, i), "Helvetica-Bold"),
            ]))
        elif status == "Missing":
            field_table.setStyle(TableStyle([
                ("TEXTCOLOR", (2, i), (2, i), colors.HexColor("#e67e22")),
            ]))

    story.append(field_table)
    story.append(Spacer(1, 0.5 * cm))

    # ── Validation Summary ─────────────────────────────────────────────────
    story.append(Paragraph("Validation Summary", styles["Heading2"]))
    valid_count   = sum(1 for s in validation.values() if s == "Valid")
    invalid_count = sum(1 for s in validation.values() if s == "Invalid")
    missing_count = sum(1 for s in validation.values() if s == "Missing")
    total = len(validation)

    summary_data = [
        ["Total Fields", str(total)],
        ["Valid",        str(valid_count)],
        ["Invalid",      str(invalid_count)],
        ["Missing",      str(missing_count)],
    ]
    summary_table = Table(summary_data, colWidths=[6 * cm, 4 * cm])
    summary_table.setStyle(TableStyle([
        ("FONTSIZE",      (0, 0), (-1, -1), 9),
        ("GRID",          (0, 0), (-1, -1), 0.5, colors.HexColor("#dddddd")),
        ("TOPPADDING",    (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING",   (0, 0), (-1, -1), 8),
        ("TEXTCOLOR",     (0, 1), (0, 1),   colors.HexColor("#2d6a4f")),
        ("TEXTCOLOR",     (0, 2), (0, 2),   colors.HexColor("#c0392b")),
        ("TEXTCOLOR",     (0, 3), (0, 3),   colors.HexColor("#e67e22")),
    ]))
    story.append(summary_table)
    story.append(Spacer(1, 0.5 * cm))

    # ── Translated Fields ──────────────────────────────────────────────────
    if translated_fields:
        story.append(Paragraph("Translated Fields", styles["Heading2"]))
        trans_rows = [["Field", "Translated Value"]]
        for k, v in translated_fields.items():
            if v:
                trans_rows.append([k, str(v)])
        trans_table = Table(trans_rows, colWidths=[5 * cm, 12 * cm])
        trans_table.setStyle(TableStyle([
            ("BACKGROUND",    (0, 0), (-1, 0),  colors.HexColor("#2d2d44")),
            ("TEXTCOLOR",     (0, 0), (-1, 0),  colors.white),
            ("FONTNAME",      (0, 0), (-1, 0),  "Helvetica-Bold"),
            ("FONTSIZE",      (0, 0), (-1, -1), 9),
            ("GRID",          (0, 0), (-1, -1), 0.5, colors.HexColor("#dddddd")),
            ("TOPPADDING",    (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ("LEFTPADDING",   (0, 0), (-1, -1), 8),
        ]))
        story.append(trans_table)
        story.append(Spacer(1, 0.5 * cm))

    # ── Raw OCR Text ───────────────────────────────────────────────────────
    story.append(Paragraph("Raw OCR Text", styles["Heading2"]))
    ocr_style = ParagraphStyle(
        "OCRText",
        parent=styles["Code"],
        fontSize=7.5,
        leading=11,
        textColor=colors.HexColor("#333333"),
    )
    truncated_ocr = ocr_text[:2000] + ("…" if len(ocr_text) > 2000 else "")
    story.append(Paragraph(truncated_ocr.replace("\n", "<br/>"), ocr_style))

    # ── Footer ─────────────────────────────────────────────────────────────
    story.append(Spacer(1, 1 * cm))
    story.append(HRFlowable(width="100%", thickness=0.5, color=colors.grey))
    story.append(Paragraph(
        "Generated by Multilingual KYC Document Intelligence System",
        ParagraphStyle("Footer", parent=styles["Normal"], fontSize=7,
                       textColor=colors.grey, alignment=TA_CENTER),
    ))

    doc.build(story)
    return output_path


def _fallback_txt_report(doc_type, fields, validation, ocr_text, output_path):
    """Plain text fallback when reportlab is not installed."""
    txt_path = output_path.replace(".pdf", ".txt")
    lines = [
        "KYC DOCUMENT INTELLIGENCE REPORT",
        "=" * 50,
        f"Generated: {datetime.now().strftime('%d %B %Y %H:%M:%S')}",
        f"Document Type: {doc_type.upper()}",
        "",
        "EXTRACTED FIELDS",
        "-" * 30,
    ]
    for field, value in fields.items():
        status = validation.get(field, "—")
        lines.append(f"  {field:<25} : {value or '—':<30} [{status}]")
    lines += ["", "RAW OCR TEXT", "-" * 30, ocr_text[:1000]]
    with open(txt_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    return txt_path


# ---------------------------------------------------------------------------
# Excel Report
# ---------------------------------------------------------------------------

def generate_excel_report(session_history: List[dict], output_path: str) -> str:
    """
    Generate an Excel workbook with one sheet per document processed.
    Also includes a summary sheet.

    Parameters
    ----------
    session_history : List of dicts, each containing doc_type, fields, validation.
    output_path     : Where to save the .xlsx file.

    Returns
    -------
    Path to the saved Excel file.
    """
    if not OPENPYXL_OK:
        return _fallback_csv_report(session_history, output_path)

    wb = openpyxl.Workbook()
    ws_summary = wb.active
    ws_summary.title = "Summary"

    _style_summary_sheet(ws_summary, session_history)

    for i, entry in enumerate(session_history, start=1):
        ws = wb.create_sheet(title=f"Doc_{i}_{entry.get('doc_type', 'unknown')[:8]}")
        _style_document_sheet(ws, entry)

    wb.save(output_path)
    return output_path


def _style_summary_sheet(ws, session_history):
    """Write and style the summary worksheet."""
    ws.append(["KYC Document Intelligence — Session Summary"])
    ws.append([f"Generated: {datetime.now().strftime('%d %B %Y %H:%M:%S')}"])
    ws.append([])
    ws.append(["#", "Document Type", "Fields Extracted", "Valid", "Invalid", "Missing"])

    header_font  = Font(bold=True, color="FFFFFF")
    header_fill  = PatternFill("solid", fgColor="1a1a2e")
    header_align = Alignment(horizontal="center")
    thin_border  = Border(
        left=Side(style="thin"), right=Side(style="thin"),
        top=Side(style="thin"), bottom=Side(style="thin"),
    )

    for col in range(1, 7):
        cell = ws.cell(row=4, column=col)
        cell.font   = header_font
        cell.fill   = header_fill
        cell.alignment = header_align
        cell.border = thin_border

    for i, entry in enumerate(session_history, start=1):
        validation = entry.get("validation", {})
        valid   = sum(1 for s in validation.values() if s == "Valid")
        invalid = sum(1 for s in validation.values() if s == "Invalid")
        missing = sum(1 for s in validation.values() if s == "Missing")
        row = [i, entry.get("doc_type", "unknown"), len(entry.get("fields", {})),
               valid, invalid, missing]
        ws.append(row)

        row_idx = ws.max_row
        for col in range(1, 7):
            ws.cell(row=row_idx, column=col).border = thin_border

    ws.column_dimensions["A"].width = 5
    ws.column_dimensions["B"].width = 20
    ws.column_dimensions["C"].width = 18
    ws.column_dimensions["D"].width = 12
    ws.column_dimensions["E"].width = 12
    ws.column_dimensions["F"].width = 12

    ws["A1"].font = Font(bold=True, size=13)
    ws.merge_cells("A1:F1")


def _style_document_sheet(ws, entry):
    """Write and style a single-document worksheet."""
    doc_type  = entry.get("doc_type", "unknown")
    fields    = entry.get("fields", {})
    validation = entry.get("validation", {})

    ws.append([f"Document Type: {doc_type.upper()}"])
    ws.append([f"Processed: {entry.get('timestamp', datetime.now().strftime('%d/%m/%Y %H:%M'))}"])
    ws.append([])
    ws.append(["Field", "Extracted Value", "Validation Status"])

    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill("solid", fgColor="2d2d44")
    for col in range(1, 4):
        cell = ws.cell(row=4, column=col)
        cell.font = header_font
        cell.fill = header_fill

    status_colors = {"Valid": "2d6a4f", "Invalid": "c0392b", "Missing": "e67e22"}

    for field, value in fields.items():
        status = validation.get(field, "—")
        ws.append([field, str(value or "—"), status])
        row_idx = ws.max_row
        color = status_colors.get(status)
        if color:
            ws.cell(row=row_idx, column=3).font = Font(color=color, bold=True)

    ws.column_dimensions["A"].width = 25
    ws.column_dimensions["B"].width = 35
    ws.column_dimensions["C"].width = 18


def _fallback_csv_report(session_history, output_path):
    """CSV fallback when openpyxl is not installed."""
    csv_path = output_path.replace(".xlsx", ".csv")
    rows = []
    for entry in session_history:
        for field, value in entry.get("fields", {}).items():
            rows.append({
                "doc_type": entry.get("doc_type"),
                "field":    field,
                "value":    value,
                "status":   entry.get("validation", {}).get(field, "—"),
                "timestamp": entry.get("timestamp", ""),
            })
    pd.DataFrame(rows).to_csv(csv_path, index=False)
    return csv_path
