"""PDF report for P70 (SAMPLE) via reportlab."""
import json
from pathlib import Path

import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (Image, PageBreak, Paragraph, SimpleDocTemplate,
                                Spacer, Table, TableStyle)

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "outputs"
TEAL = colors.HexColor("#0f766e")


def table(df, cols, widths=None):
    data = [[str(c) for c in cols]]
    for _, row in df.iterrows():
        data.append([f"{row[c]:,.2f}" if isinstance(row[c], float)
                     else f"{row[c]:,}" if isinstance(row[c], int)
                     else str(row[c]) for c in cols])
    t = Table(data, colWidths=widths, repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), TEAL),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1),
         [colors.white, colors.HexColor("#f0fdfa")]),
    ]))
    return t


def build():
    s = json.loads((OUT / "clinic_operations_summary_SAMPLE.json")
                   .read_text())
    seg = pd.read_csv(OUT / "no_show_by_segment_SAMPLE.csv")
    ob = pd.read_csv(OUT / "overbooking_simulation_SAMPLE.csv")
    recs = pd.read_csv(OUT / "recommendations_SAMPLE.csv")
    h, u, r = s["headline"], s["utilisation"], s["revenue"]
    rem = s["reminder_analysis"]
    eff = rem["effect_reminder_minus_none"]
    styles = getSampleStyleSheet()
    story = []
    P = lambda text, style="BodyText": story.append(
        Paragraph(text, styles[style]))
    P("Healthcare Appointment No-Show &amp; Clinic Operations Pack",
      "Title")
    P("Indus Care Clinic (fictional) - SAMPLE delivery on synthetic "
      "data, seed 70, 1 Jan - 30 Jun 2026. Not real client work; no "
      "real patient or clinic is described.", "Heading3")
    P(f"<b>Headline:</b> {s['clean_appointments']:,} clean appointments "
      f"({s['quarantined_rows']} defective rows quarantined). "
      f"No-show rate <b>{h['no_show_rate_pct']:.2f}%</b> "
      f"({h['no_shows']:,} no-shows; cancellations "
      f"{h['cancellation_rate_pct']:.2f}% excluded from that rate). "
      f"Revenue lost to no-shows <b>PKR "
      f"{r['revenue_lost_no_show_pkr']:,}</b> against PKR "
      f"{r['collected_fee_pkr']:,} collected. Booked slot utilisation "
      f"{u['booked_utilisation_pct']:.2f}%, used utilisation "
      f"{u['used_utilisation_pct']:.2f}%. Late arrivals over 5 minutes: "
      f"{s['late_arrivals']['late_rate_pct']:.2f}% of attended.")
    P("Where no-shows concentrate", "Heading2")
    for seg_type, title in [("department", "By department"),
                            ("channel", "By booking channel"),
                            ("lead_band", "By lead time")]:
        P(title, "Heading3")
        story.append(table(
            seg[seg["segment_type"] == seg_type],
            ["segment", "booked", "no_shows", "no_show_rate_pct",
             "revenue_lost_pkr"]))
        story.append(Spacer(1, 4 * mm))
    story.append(Image(str(OUT / "no_show_lead_reminder_SAMPLE.png"),
                       width=170 * mm, height=68 * mm))
    story.append(Image(
        str(OUT / "no_show_department_channel_SAMPLE.png"),
        width=170 * mm, height=68 * mm))
    P("Do reminders work?", "Heading2")
    P(f"Among bookings made at least 1 day ahead "
      f"({rem['eligible_booked']:,}), the reminder group no-show rate "
      f"is {rem['reminder']['no_show_rate_pct']:.2f}% vs "
      f"{rem['no_reminder']['no_show_rate_pct']:.2f}% without - a raw "
      f"gap of {eff['diff_pp']:.2f} percentage points (95% CI "
      f"{eff['ci95_low_pp']:.2f} to {eff['ci95_high_pp']:.2f} pp, "
      f"two-proportion z = {eff['z']:.2f}). <b>Honest caveat:</b> "
      f"reminders were not assigned randomly in this SAMPLE data - "
      f"follow-ups and phone/WhatsApp bookings receive them more "
      f"often - so part of the raw gap is patient mix, not the "
      f"reminder itself. The lead-band-stratified table in the "
      f"workbook narrows this, and a short randomised reminder trial "
      f"is the recommended way to get a causal number.")
    story.append(PageBreak())
    P("Monthly trend", "Heading2")
    story.append(Image(str(OUT / "monthly_trend_SAMPLE.png"),
                       width=170 * mm, height=76 * mm))
    P("Overbooking policy simulation", "Heading2")
    P(f"Exact binomial model for a 20-slot session at show probability "
      f"p = {s['overbooking']['p_show']:.3f} (attended / all booked; "
      f"cancellations count as not showing, which is conservative). "
      f"Patients are assumed independent with equal show probability - "
      f"a simplification stated openly. Recommendation rule: largest "
      f"overbook keeping P(overflow of 2+ patients) at or below 10%, "
      f"which gives <b>+{s['overbooking']['recommended_overbook_slots']}"
      f" slot(s)</b> per 20-slot session.")
    story.append(table(ob, ["overbook_slots", "booked",
                            "expected_filled_slots",
                            "expected_idle_slots",
                            "expected_overflow_patients",
                            "prob_overflow_2plus_pct"]))
    story.append(Spacer(1, 4 * mm))
    story.append(Image(str(OUT / "overbooking_simulation_SAMPLE.png"),
                       width=170 * mm, height=76 * mm))
    P("Recommendations", "Heading2")
    for _, row in recs.iterrows():
        P(f"<b>{int(row['priority'])}. {row['recommendation']}</b><br/>"
          f"Evidence: {row['evidence']}<br/>Expected impact: "
          f"{row['expected_impact']}")
        story.append(Spacer(1, 2 * mm))
    P("Data quality &amp; verification", "Heading2")
    P(f"{s['raw_rows']:,} raw rows -&gt; {s['clean_appointments']:,} "
      f"clean + {s['quarantined_rows']} quarantined (duplicates, "
      f"invalid status, missing doctor, negative duration/fee, "
      f"booked-after-slot, future-dated, unknown department). Every "
      f"headline is recomputed independently in src/checks.py "
      f"({s['verification_checks']:,} checks), cross-checked against "
      f"the SQL in sql/ run on the SQLite database. Method, "
      f"assumptions and limitations: docs/method.md.")
    path = OUT / "clinic_operations_report_SAMPLE.pdf"
    SimpleDocTemplate(str(path), pagesize=A4,
                      title="P70 Clinic Operations (SAMPLE)",
                      author="Muhammad Hashir").build(story)
    return path


if __name__ == "__main__":
    print(build())
