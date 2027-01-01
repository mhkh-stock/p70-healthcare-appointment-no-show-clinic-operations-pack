"""Independent verification for P70 (SAMPLE).

Recomputes headlines from the raw CSV with plain dict loops (a
different code path from metrics.py/pandas), verifies the quarantine
recovers exactly the planted defects, cross-checks SQL vs Python,
recomputes the overbooking binomial math, checks workbook formulas
and PDF, and tests hand-computed variant inputs.
"""
import csv
import json
import math
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "outputs"
DEPARTMENTS = {"General Medicine", "Paediatrics", "Gynaecology",
               "Dental", "Physiotherapy", "Dermatology"}


def run_checks():
    passed, failures = 0, []

    def check(name, cond):
        nonlocal passed
        if cond:
            passed += 1
        else:
            failures.append(name)

    def close(name, a, b, tol=0.01):
        check(f"{name}: {a} vs {b}", abs(a - b) <= tol)

    summary = json.loads(
        (OUT / "clinic_operations_summary_SAMPLE.json").read_text())
    with (ROOT / "data/raw/appointments_SAMPLE.csv").open() as f:
        raw = list(csv.DictReader(f))
    with (ROOT / "data/raw/planted_defects_SAMPLE.csv").open() as f:
        ledger = list(csv.DictReader(f))
    with (OUT / "quarantine_SAMPLE.csv").open() as f:
        quar = list(csv.DictReader(f))

    # Quarantine recovers exactly the planted defects.
    check("quarantine count == planted count",
          len(quar) == len(ledger))
    check("quarantine row_uid set == planted set",
          {int(r["row_uid"]) for r in quar}
          == {int(r["row_uid"]) for r in ledger})
    check("summary quarantined == ledger",
          summary["quarantined_rows"] == len(ledger))
    check("raw = clean + quarantined",
          len(raw) == summary["clean_appointments"] + len(quar))

    # Independent dict-loop recomputation over clean rows.
    quar_uids = {int(r["row_uid"]) for r in quar}
    clean = [r for r in raw if int(r["row_uid"]) not in quar_uids]
    check("clean count matches summary",
          len(clean) == summary["clean_appointments"])
    seen_ids = set()
    for r in clean:
        check("clean status valid",
              r["status"] in ("attended", "no_show", "cancelled"))
        check("clean department known", r["department"] in DEPARTMENTS)
        check("clean doctor present", bool(r["doctor"].strip()))
        check("clean slot minutes positive", int(r["slot_minutes"]) > 0)
        check("clean fee non-negative", int(r["fee_pkr"]) >= 0)
        check("clean lead non-negative", int(r["lead_days"]) >= 0)
        check("clean appointment_id unique",
              r["appointment_id"] not in seen_ids)
        seen_ids.add(r["appointment_id"])
    attended = [r for r in clean if r["status"] == "attended"]
    no_shows = [r for r in clean if r["status"] == "no_show"]
    cancelled = [r for r in clean if r["status"] == "cancelled"]
    h = summary["headline"]
    check("attended count", len(attended) == h["attended"])
    check("no-show count", len(no_shows) == h["no_shows"])
    check("cancellation count", len(cancelled) == h["cancellations"])
    rate = 100 * len(no_shows) / (len(attended) + len(no_shows))
    close("no-show rate recomputed", rate, h["no_show_rate_pct"], 0.001)
    check("no-show rate in [0,100]", 0 <= rate <= 100)
    rev_lost = sum(int(r["fee_pkr"]) for r in no_shows)
    check("revenue lost recomputed",
          rev_lost == summary["revenue"]["revenue_lost_no_show_pkr"])
    collected = sum(int(r["fee_pkr"]) for r in attended)
    check("collected fees recomputed",
          collected == summary["revenue"]["collected_fee_pkr"])
    booked_min = sum(int(r["slot_minutes"]) for r in clean)
    used_min = sum(int(r["slot_minutes"]) for r in attended)
    u = summary["utilisation"]
    check("booked minutes recomputed", booked_min == u["booked_minutes"])
    check("used minutes recomputed", used_min == u["used_minutes"])
    close("booked utilisation",
          100 * booked_min / u["roster_minutes"],
          u["booked_utilisation_pct"], 0.001)
    check("utilisation ordering sane",
          0 < u["used_utilisation_pct"] < u["booked_utilisation_pct"] <= 100)
    late = [r for r in attended if int(r["late_minutes"]) > 5]
    check("late arrivals recomputed",
          len(late) == summary["late_arrivals"]["late_over_5min"])

    # Reminder effect: sign, magnitude, CI contains diff.
    elig = [r for r in clean if int(r["lead_days"]) >= 1]
    def ns_rate(rows):
        denom = [r for r in rows if r["status"] != "cancelled"]
        return 100 * sum(r["status"] == "no_show" for r in denom) / len(denom)
    rem_rate = ns_rate([r for r in elig if r["reminder_sent"] == "1"])
    nor_rate = ns_rate([r for r in elig if r["reminder_sent"] == "0"])
    rem = summary["reminder_analysis"]
    close("reminder rate recomputed", rem_rate,
          rem["reminder"]["no_show_rate_pct"], 0.001)
    close("no-reminder rate recomputed", nor_rate,
          rem["no_reminder"]["no_show_rate_pct"], 0.001)
    eff = rem["effect_reminder_minus_none"]
    check("reminder effect sign negative (planted driver)",
          eff["diff_pp"] < 0)
    close("reminder diff = rate gap", rem_rate - nor_rate,
          eff["diff_pp"], 0.001)
    check("CI contains diff",
          eff["ci95_low_pp"] <= eff["diff_pp"] <= eff["ci95_high_pp"])
    check("reminder p-value tiny", eff["p_value"] < 0.001)
    for s in rem["stratified_by_lead_band"]:
        check("stratum rates in [0,100]",
              0 <= s["reminder_rate_pct"] <= 100
              and 0 <= s["no_reminder_rate_pct"] <= 100)

    # Segment CSV: department booked sums to clean total, rates sane.
    with (OUT / "no_show_by_segment_SAMPLE.csv").open() as f:
        segs = list(csv.DictReader(f))
    for seg_type in {r["segment_type"] for r in segs}:
        rows = [r for r in segs if r["segment_type"] == seg_type]
        check(f"{seg_type} booked sums to clean",
              sum(int(r["booked"]) for r in rows) == len(clean))
        for r in rows:
            check(f"{seg_type}/{r['segment']} rate in [0,100]",
                  0 <= float(r["no_show_rate_pct"]) <= 100)
    lead_rows = {r["segment"]: float(r["no_show_rate_pct"])
                 for r in segs if r["segment_type"] == "lead_band"}
    check("lead-time gradient: 15+ days worse than same-day",
          lead_rows["15+ days"] > lead_rows["0 (same day)"])

    # SQL vs Python agreement.
    con = sqlite3.connect(ROOT / "data/processed/induscare_SAMPLE.db")
    sql_clean, sql_ns, sql_rate, sql_rev = con.execute(
        "SELECT COUNT(*), SUM(status='no_show'), "
        "100.0*SUM(status='no_show')"
        "/SUM(status IN ('attended','no_show')), "
        "SUM(CASE WHEN status='no_show' THEN fee_pkr ELSE 0 END) "
        "FROM appointments").fetchone()
    check("SQL clean count", sql_clean == len(clean))
    check("SQL no-show count", sql_ns == len(no_shows))
    close("SQL no-show rate", sql_rate, h["no_show_rate_pct"], 0.001)
    check("SQL revenue lost", sql_rev == rev_lost)
    sql_quar = con.execute("SELECT COUNT(*) FROM quarantine").fetchone()[0]
    check("SQL quarantine count", sql_quar == len(quar))
    sql_roster = con.execute(
        "SELECT SUM(available_minutes) FROM capacity").fetchone()[0]
    check("SQL roster minutes", sql_roster == u["roster_minutes"])
    con.close()

    # Overbooking math recomputed independently.
    ob = summary["overbooking"]
    p = len(attended) / len(clean)
    close("p_show recomputed", p, ob["p_show"], 1e-6)
    for row in ob["table"]:
        booked, cap = row["booked"], row["session_capacity_slots"]
        exp_filled = sum(
            math.comb(booked, x) * p ** x * (1 - p) ** (booked - x)
            * min(x, cap) for x in range(booked + 1))
        p_over2 = sum(
            math.comb(booked, x) * p ** x * (1 - p) ** (booked - x)
            for x in range(cap + 2, booked + 1))
        close(f"overbook +{row['overbook_slots']} expected filled",
              exp_filled, row["expected_filled_slots"], 0.001)
        close(f"overbook +{row['overbook_slots']} P(overflow>=2)",
              100 * p_over2, row["prob_overflow_2plus_pct"], 0.01)
        check("filled + idle = capacity",
              abs(row["expected_filled_slots"]
                  + row["expected_idle_slots"] - cap) < 0.001)
    rec = ob["recommended_overbook_slots"]
    rec_row = [r for r in ob["table"] if r["overbook_slots"] == rec][0]
    check("recommendation respects 10% risk rule",
          rec_row["prob_overflow_2plus_pct"] <= 10.0)
    if rec < max(r["overbook_slots"] for r in ob["table"]):
        nxt = [r for r in ob["table"]
               if r["overbook_slots"] == rec + 1][0]
        check("next overbook level breaks the rule (maximal)",
              nxt["prob_overflow_2plus_pct"] > 10.0)

    # Variant inputs: binomial edges + two-proportion known values.
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import metrics
    check("lead_band(0)", metrics.lead_band(0) == "0 (same day)")
    check("lead_band(3)", metrics.lead_band(3) == "1-3 days")
    check("lead_band(4)", metrics.lead_band(4) == "4-7 days")
    check("lead_band(14)", metrics.lead_band(14) == "8-14 days")
    check("lead_band(15)", metrics.lead_band(15) == "15+ days")
    same = metrics.two_proportion(50, 100, 50, 100)
    close("two-proportion equal rates diff 0", same["diff_pp"], 0.0, 1e-9)
    close("two-proportion equal rates p=1", same["p_value"], 1.0, 1e-9)
    diff = metrics.two_proportion(10, 100, 20, 100)
    close("two-proportion 10% vs 20% diff -10pp", diff["diff_pp"],
          -10.0, 1e-9)
    check("two-proportion CI ordered",
          diff["ci95_low_pp"] < diff["diff_pp"] < diff["ci95_high_pp"])

    # Workbook + PDF + charts exist and are sane.
    from openpyxl import load_workbook
    wb = load_workbook(OUT / "clinic_operations_workbook_SAMPLE.xlsx")
    check("workbook sheets", {"Dashboard", "Segments", "Monthly trend",
          "Doctor scorecard", "Overbooking", "Recommendations",
          "Data quality"} <= set(wb.sheetnames))
    dash = wb["Dashboard"]
    check("dashboard no-show rate is a live formula",
          str(dash["B7"].value).startswith("="))
    check("dashboard reminder gap is a live formula",
          str(dash["B15"].value).startswith("="))
    pdf = OUT / "clinic_operations_report_SAMPLE.pdf"
    check("PDF exists and non-trivial",
          pdf.exists() and pdf.stat().st_size > 20000)
    check("PDF header", pdf.read_bytes()[:4] == b"%PDF")
    for name in ("no_show_lead_reminder_SAMPLE.png",
                 "no_show_department_channel_SAMPLE.png",
                 "monthly_trend_SAMPLE.png",
                 "overbooking_simulation_SAMPLE.png"):
        pth = OUT / name
        check(f"chart {name} exists",
              pth.exists() and pth.stat().st_size > 5000)

    # Docs carry the SAMPLE label and the recorded check count.
    readme = (ROOT / "README.md").read_text()
    check("readme check count",
          f"{summary['verification_checks']:,}" in readme
          or str(summary["verification_checks"]) in readme)
    check("summary verification_checks positive",
          summary["verification_checks"] > 0)
    for doc in ("README.md", "DOCUMENTATION.md", "PACKAGE-NOTE.md",
                "docs/method.md", "docs/data_dictionary.md",
                "data/README.md"):
        check(f"{doc} labelled SAMPLE",
              "SAMPLE" in (ROOT / doc).read_text())
    lic = (ROOT / "LICENSE").read_bytes()
    check("LICENSE is canonical 270 bytes", len(lic) == 270)

    return passed, passed + len(failures), failures


if __name__ == "__main__":
    passed, total, failures = run_checks()
    for f in failures:
        print("FAIL:", f)
    print(f"checks: {passed}/{total}")
    sys.exit(1 if failures else 0)
