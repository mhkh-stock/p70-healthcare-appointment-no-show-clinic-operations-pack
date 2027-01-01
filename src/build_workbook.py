"""Excel workbook for P70 (SAMPLE) with live formulas on Dashboard."""
import json
from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "outputs"
HEADER_FILL = PatternFill("solid", fgColor="0F766E")
HEADER_FONT = Font(bold=True, color="FFFFFF")
TITLE_FONT = Font(bold=True, size=14, color="0F766E")


def write_table(ws, df, start_row=1):
    for j, col in enumerate(df.columns, 1):
        c = ws.cell(row=start_row, column=j, value=col)
        c.fill, c.font = HEADER_FILL, HEADER_FONT
    for i, (_, row) in enumerate(df.iterrows(), start_row + 1):
        for j, val in enumerate(row, 1):
            ws.cell(row=i, column=j, value=val)
    for j, col in enumerate(df.columns, 1):
        width = max(14, min(42, len(str(col)) + 4))
        ws.column_dimensions[get_column_letter(j)].width = width
    ws.freeze_panes = ws.cell(row=start_row + 1, column=1).coordinate
    return start_row + len(df)


def build():
    summary = json.loads(
        (OUT / "clinic_operations_summary_SAMPLE.json").read_text())
    seg = pd.read_csv(OUT / "no_show_by_segment_SAMPLE.csv")
    monthly = pd.read_csv(OUT / "monthly_trend_SAMPLE.csv")
    doctors = pd.read_csv(OUT / "doctor_scorecard_SAMPLE.csv")
    ob = pd.read_csv(OUT / "overbooking_simulation_SAMPLE.csv")
    recs = pd.read_csv(OUT / "recommendations_SAMPLE.csv")
    dq = pd.read_csv(OUT / "data_quality_SAMPLE.csv")

    wb = Workbook()
    ws = wb.active
    ws.title = "Dashboard"
    h, u, r = summary["headline"], summary["utilisation"], summary["revenue"]
    rem = summary["reminder_analysis"]
    ws["A1"] = ("P70 Clinic Operations - Indus Care Clinic "
                "(SAMPLE, fictional)")
    ws["A1"].font = TITLE_FONT
    ws["A2"] = ("Synthetic data, seed 70. Not real client work. "
                "Yellow cells are live Excel formulas.")
    rows = [
        ("Clean appointments", h["booked"], None),
        ("Attended", h["attended"], None),
        ("No-shows", h["no_shows"], None),
        ("Cancellations", h["cancellations"], None),
        ("No-show rate % (excl. cancellations)", None,
         "=100*B5/(B4+B5)"),
        ("Cancellation rate %", None, "=100*B6/B3"),
        ("Revenue lost to no-shows (PKR)", r["revenue_lost_no_show_pkr"],
         None),
        ("Collected fees (PKR)", r["collected_fee_pkr"], None),
        ("Booked utilisation %", u["booked_utilisation_pct"], None),
        ("Used utilisation %", u["used_utilisation_pct"], None),
        ("Reminder group no-show %",
         rem["reminder"]["no_show_rate_pct"], None),
        ("No-reminder group no-show %",
         rem["no_reminder"]["no_show_rate_pct"], None),
        ("Raw reminder gap (pp, confounded)", None, "=B13-B14"),
        ("Recommended overbook per 20-slot session",
         summary["overbooking"]["recommended_overbook_slots"], None),
        ("Verification checks passed",
         summary["verification_checks"], None),
    ]
    # B3..B17 in order above; formulas reference those cells.
    for i, (label, value, formula) in enumerate(rows, 3):
        ws.cell(row=i, column=1, value=label)
        c = ws.cell(row=i, column=2, value=formula if formula else value)
        if formula:
            c.fill = PatternFill("solid", fgColor="FEF9C3")
        if isinstance(value, float) or formula:
            c.number_format = '#,##0.00'
        else:
            c.number_format = '#,##0'
    ws.column_dimensions["A"].width = 48
    ws.column_dimensions["B"].width = 20

    for title, df in [("Segments", seg), ("Monthly trend", monthly),
                      ("Doctor scorecard", doctors),
                      ("Overbooking", ob), ("Recommendations", recs),
                      ("Data quality", dq)]:
        sheet = wb.create_sheet(title)
        sheet.cell(row=1, column=1,
                   value=f"{title} (SAMPLE)").font = TITLE_FONT
        write_table(sheet, df, start_row=2)
    path = OUT / "clinic_operations_workbook_SAMPLE.xlsx"
    wb.save(path)
    return path


if __name__ == "__main__":
    print(build())
