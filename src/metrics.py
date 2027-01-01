"""Clean, load SQLite, and compute all P70 SAMPLE metrics.

No-show rate = no_show / (attended + no_show); cancellations are
excluded from that denominator and reported separately. Reminder
effect is measured only on appointments booked >= 1 day ahead
(same-day walk-ins cannot receive a reminder), with a two-proportion
z-test, a 95% CI for the difference, and a lead-band-stratified
table because reminder assignment in the SAMPLE data is confounded
(follow-ups and phone/WhatsApp bookings get reminders more often).
Overbooking uses an exact binomial model; assumptions in
docs/method.md.
"""
import json
import math
import sqlite3
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
AS_OF = date(2026, 6, 30)
DEPARTMENTS = ["General Medicine", "Paediatrics", "Gynaecology",
               "Dental", "Physiotherapy", "Dermatology"]
DOCTORS = {
    "General Medicine": ["Dr. A. Raza", "Dr. S. Iqbal"],
    "Paediatrics": ["Dr. M. Tariq", "Dr. H. Aslam"],
    "Gynaecology": ["Dr. F. Noor", "Dr. R. Akhtar"],
    "Dental": ["Dr. B. Shah"],
    "Physiotherapy": ["Dr. K. Mehmood"],
    "Dermatology": ["Dr. N. Fatima", "Dr. O. Farooq"],
}
LEAD_BANDS = ["0 (same day)", "1-3 days", "4-7 days", "8-14 days",
              "15+ days"]


def lead_band(days):
    if days == 0:
        return "0 (same day)"
    if days <= 3:
        return "1-3 days"
    if days <= 7:
        return "4-7 days"
    if days <= 14:
        return "8-14 days"
    return "15+ days"


def quarantine_reason(row, seen_ids):
    """First failing rule, in fixed order; None if clean."""
    if row["appointment_id"] in seen_ids:
        return "duplicate_appointment_id"
    if row["status"] not in ("attended", "no_show", "cancelled"):
        return "invalid_status"
    if row["department"] not in DEPARTMENTS:
        return "unknown_department"
    if not str(row["doctor"]).strip():
        return "missing_doctor"
    if row["slot_minutes"] <= 0:
        return "non_positive_slot_minutes"
    if row["fee_pkr"] < 0:
        return "negative_fee"
    if row["lead_days"] < 0 or row["booked_at"] > row["slot_start"]:
        return "booked_after_slot"
    if row["slot_start"].date() > AS_OF:
        return "future_dated_slot"
    return None


def load():
    raw = pd.read_csv(ROOT / "data/raw/appointments_SAMPLE.csv",
                      keep_default_na=False)
    raw["slot_start"] = pd.to_datetime(raw["slot_start"])
    raw["booked_at"] = pd.to_datetime(raw["booked_at"])
    raw = raw.sort_values("row_uid").reset_index(drop=True)
    seen, reasons = set(), []
    for _, row in raw.iterrows():
        reason = quarantine_reason(row, seen)
        reasons.append(reason)
        if reason is None:
            seen.add(row["appointment_id"])
    raw["quarantine_reason"] = reasons
    clean = raw[raw["quarantine_reason"].isna()].copy()
    quar = raw[raw["quarantine_reason"].notna()].copy()
    clean["lead_band"] = clean["lead_days"].map(lead_band)
    clean["month"] = clean["slot_start"].dt.strftime("%Y-%m")
    clean["weekday"] = clean["slot_start"].dt.day_name()
    clean["time_band"] = clean["slot_start"].dt.hour.map(
        lambda h: "09:00-11:59" if h < 12 else "12:00-14:00")
    return raw, clean, quar


def capacity_frame():
    rows, d = [], date(2026, 1, 1)
    while d <= AS_OF:
        if d.weekday() < 6:
            mins = 180 if d.weekday() == 5 else 300
            for dept, docs in DOCTORS.items():
                for doc in docs:
                    rows.append({"doctor": doc, "department": dept,
                                 "work_date": d.isoformat(),
                                 "available_minutes": mins})
        d += timedelta(days=1)
    return pd.DataFrame(rows)


def build_db(clean, quar, capacity):
    db = ROOT / "data/processed/induscare_SAMPLE.db"
    if db.exists():
        db.unlink()
    con = sqlite3.connect(db)
    con.executescript((ROOT / "sql/00_schema.sql").read_text())
    cols = ["row_uid", "appointment_id", "patient_id", "department",
            "doctor", "slot_start", "slot_minutes", "booked_at",
            "lead_days", "channel", "visit_type", "age_band",
            "distance_band", "reminder_sent", "status",
            "late_minutes", "fee_pkr"]
    df = clean[cols].copy()
    df["slot_start"] = df["slot_start"].dt.strftime("%Y-%m-%d %H:%M:%S")
    df["booked_at"] = df["booked_at"].dt.strftime("%Y-%m-%d %H:%M:%S")
    df.to_sql("appointments", con, if_exists="append", index=False)
    quar[["row_uid", "appointment_id", "quarantine_reason"]].rename(
        columns={"quarantine_reason": "reason"}).to_sql(
        "quarantine", con, if_exists="append", index=False)
    capacity.to_sql("capacity", con, if_exists="append", index=False)
    con.commit()
    con.close()
    return db


def rate_block(df):
    denom = int(df["status"].isin(["attended", "no_show"]).sum())
    ns = int((df["status"] == "no_show").sum())
    return {
        "booked": int(len(df)),
        "attended": int((df["status"] == "attended").sum()),
        "no_shows": ns,
        "cancellations": int((df["status"] == "cancelled").sum()),
        "no_show_rate_pct": round(100 * ns / denom, 4) if denom else 0.0,
        "cancellation_rate_pct": round(
            100 * (df["status"] == "cancelled").mean(), 4) if len(df) else 0.0,
        "revenue_lost_pkr": int(df.loc[df["status"] == "no_show",
                                       "fee_pkr"].sum()),
    }


def segment_table(clean, column, order=None):
    rows = []
    for value, grp in clean.groupby(column):
        rows.append({"segment_type": column, "segment": str(value),
                     **rate_block(grp)})
    df = pd.DataFrame(rows)
    if order:
        df["__o"] = df["segment"].map({v: i for i, v in enumerate(order)})
        df = df.sort_values("__o").drop(columns="__o")
    else:
        df = df.sort_values("no_show_rate_pct", ascending=False)
    return df.reset_index(drop=True)


def two_proportion(x1, n1, x2, n2):
    """Rate difference (group1 - group2) in pp, 95% CI, z, p-value."""
    p1, p2 = x1 / n1, x2 / n2
    diff = p1 - p2
    se = math.sqrt(p1 * (1 - p1) / n1 + p2 * (1 - p2) / n2)
    pooled = (x1 + x2) / (n1 + n2)
    se_pool = math.sqrt(pooled * (1 - pooled) * (1 / n1 + 1 / n2))
    z = diff / se_pool if se_pool else 0.0
    p_value = math.erfc(abs(z) / math.sqrt(2))
    return {"diff_pp": round(100 * diff, 4),
            "ci95_low_pp": round(100 * (diff - 1.96 * se), 4),
            "ci95_high_pp": round(100 * (diff + 1.96 * se), 4),
            "z": round(z, 4), "p_value": p_value}


def reminder_analysis(clean):
    elig = clean[clean["lead_days"] >= 1]
    rem = elig[elig["reminder_sent"] == 1]
    nor = elig[elig["reminder_sent"] == 0]
    def xn(df):
        denom = df["status"].isin(["attended", "no_show"])
        return int((df["status"] == "no_show").sum()), int(denom.sum())
    x1, n1 = xn(rem)
    x2, n2 = xn(nor)
    test = two_proportion(x1, n1, x2, n2)
    # Stratified by lead band (confounding check).
    strata = []
    for band in LEAD_BANDS[1:]:
        sub = elig[elig["lead_band"] == band]
        r, nr = sub[sub["reminder_sent"] == 1], sub[sub["reminder_sent"] == 0]
        if len(r) and len(nr):
            strata.append({
                "lead_band": band,
                "reminder_rate_pct": rate_block(r)["no_show_rate_pct"],
                "no_reminder_rate_pct": rate_block(nr)["no_show_rate_pct"],
                "reminder_booked": int(len(r)),
                "no_reminder_booked": int(len(nr))})
    return {
        "eligible_booked": int(len(elig)),
        "reminder": rate_block(rem),
        "no_reminder": rate_block(nor),
        "effect_reminder_minus_none": test,
        "stratified_by_lead_band": strata,
        "note": ("Reminder assignment is not randomised in the SAMPLE "
                 "data (follow-ups and phone/WhatsApp bookings receive "
                 "reminders more often), so the raw difference mixes "
                 "the reminder effect with patient-mix differences. "
                 "The stratified table and a randomised reminder trial "
                 "are the honest next steps; do not read the raw gap "
                 "as a causal effect."),
    }


def overbooking(clean, capacity_slots=20, max_overbook=6):
    """Exact binomial: book C+k into a C-slot session.

    p_show = attended / all booked (cancellations count as not
    showing; conservative, stated in docs/method.md). Patients are
    assumed independent with the same p_show.
    """
    p_show = float((clean["status"] == "attended").mean())
    rows = []
    for k in range(max_overbook + 1):
        booked = capacity_slots + k
        exp_filled = exp_overflow = p_overflow = p_over2 = 0.0
        for x in range(booked + 1):
            prob = (math.comb(booked, x) * p_show ** x
                    * (1 - p_show) ** (booked - x))
            exp_filled += prob * min(x, capacity_slots)
            exp_overflow += prob * max(x - capacity_slots, 0)
            if x > capacity_slots:
                p_overflow += prob
            if x >= capacity_slots + 2:
                p_over2 += prob
        rows.append({
            "session_capacity_slots": capacity_slots,
            "overbook_slots": k,
            "booked": booked,
            "p_show": round(p_show, 6),
            "expected_filled_slots": round(exp_filled, 4),
            "expected_idle_slots": round(capacity_slots - exp_filled, 4),
            "expected_overflow_patients": round(exp_overflow, 4),
            "prob_any_overflow_pct": round(100 * p_overflow, 2),
            "prob_overflow_2plus_pct": round(100 * p_over2, 2),
        })
    df = pd.DataFrame(rows)
    # Recommendation rule (stated, not hidden): largest overbook with
    # P(overflow >= 2 patients) <= 10%.
    ok = df[df["prob_overflow_2plus_pct"] <= 10.0]
    rec_k = int(ok["overbook_slots"].max()) if len(ok) else 0
    return df, rec_k, p_show


def build():
    raw, clean, quar = load()
    capacity = capacity_frame()
    build_db(clean, quar, capacity)
    out = ROOT / "outputs"
    headline = rate_block(clean)
    roster_min = int(capacity["available_minutes"].sum())
    booked_min = int(clean["slot_minutes"].sum())
    used_min = int(clean.loc[clean["status"] == "attended",
                             "slot_minutes"].sum())
    attended = clean[clean["status"] == "attended"]
    late = attended[attended["late_minutes"] > 5]
    reminder = reminder_analysis(clean)
    ob, rec_k, p_show = overbooking(clean)

    segments = pd.concat([
        segment_table(clean, "department"),
        segment_table(clean, "channel"),
        segment_table(clean, "lead_band", LEAD_BANDS),
        segment_table(clean, "visit_type"),
        segment_table(clean, "age_band"),
        segment_table(clean, "distance_band"),
        segment_table(clean, "weekday",
                      ["Monday", "Tuesday", "Wednesday", "Thursday",
                       "Friday", "Saturday"]),
        segment_table(clean, "time_band"),
    ], ignore_index=True)
    monthly = segment_table(clean, "month",
                            sorted(clean["month"].unique()))
    doctors = segment_table(clean, "doctor")
    doctors = doctors.merge(
        clean.groupby("doctor")["department"].first().rename("department"),
        left_on="segment", right_index=True)
    dq = (quar.groupby("quarantine_reason").size()
          .rename("rows_quarantined").reset_index()
          .rename(columns={"quarantine_reason": "reason"})
          .sort_values(["rows_quarantined", "reason"],
                       ascending=[False, True]))

    dept = segments[segments["segment_type"] == "department"]
    worst_dept = dept.iloc[0]
    lead = segments[segments["segment_type"] == "lead_band"]
    recs = pd.DataFrame([
        {"priority": 1, "recommendation":
         "Send reminders to every booking made >=1 day ahead and run a "
         "4-week randomised reminder trial to measure the true effect",
         "evidence": f"Reminder group no-show "
                     f"{reminder['reminder']['no_show_rate_pct']:.2f}% vs "
                     f"{reminder['no_reminder']['no_show_rate_pct']:.2f}% "
                     f"without (raw gap "
                     f"{reminder['effect_reminder_minus_none']['diff_pp']:.2f} pp, "
                     f"confounded - see method note)",
         "expected_impact": "Fewer empty slots; trial gives a causal "
                            "number before scaling spend"},
        {"priority": 2, "recommendation":
         "Shorten booking horizon / confirm long-lead bookings 48h ahead",
         "evidence": f"No-show rises from "
                     f"{lead.iloc[0]['no_show_rate_pct']:.2f}% same-day to "
                     f"{lead.iloc[-1]['no_show_rate_pct']:.2f}% at 15+ days",
         "expected_impact": "Targets the highest-risk segment"},
        {"priority": 3, "recommendation":
         f"Overbook {rec_k} extra slot(s) per 20-slot session, "
         f"review monthly",
         "evidence": f"Binomial model at p_show={p_show:.3f}: "
                     f"P(overflow >=2) stays <=10% at +{rec_k}",
         "expected_impact": "Recovers idle capacity with bounded "
                            "overflow risk (assumptions stated)"},
        {"priority": 4, "recommendation":
         f"Focus first on {worst_dept['segment']} "
         f"({worst_dept['no_show_rate_pct']:.2f}% no-show, highest rate) "
         f"and {dept.loc[dept['revenue_lost_pkr'].idxmax(), 'segment']} "
         f"(PKR {int(dept['revenue_lost_pkr'].max()):,} lost, largest "
         f"PKR loss)",
         "evidence": "Highest department no-show rate and largest "
                     "department revenue loss are different departments",
         "expected_impact": "Largest PKR recovery per fix"},
        {"priority": 5, "recommendation":
         "Offer waitlist backfill for cancellations and same-day "
         "confirmation for online-portal bookings",
         "evidence": f"Cancellations are "
                     f"{headline['cancellation_rate_pct']:.2f}% of bookings; "
                     f"online portal is a high no-show channel",
         "expected_impact": "Refills freed slots instead of idling them"},
    ])

    clean_out = clean.drop(columns=["quarantine_reason"]).copy()
    for c in ("slot_start", "booked_at"):
        clean_out[c] = clean_out[c].dt.strftime("%Y-%m-%d %H:%M:%S")
    clean_out.to_csv(out / "clean_appointments_SAMPLE.csv", index=False)
    quar_out = quar[["row_uid", "appointment_id", "department", "doctor",
                     "slot_start", "status", "quarantine_reason"]].copy()
    quar_out["slot_start"] = quar_out["slot_start"].dt.strftime(
        "%Y-%m-%d %H:%M:%S")
    quar_out.to_csv(out / "quarantine_SAMPLE.csv", index=False)
    segments.to_csv(out / "no_show_by_segment_SAMPLE.csv", index=False)
    monthly.to_csv(out / "monthly_trend_SAMPLE.csv", index=False)
    doctors.to_csv(out / "doctor_scorecard_SAMPLE.csv", index=False)
    ob.to_csv(out / "overbooking_simulation_SAMPLE.csv", index=False)
    recs.to_csv(out / "recommendations_SAMPLE.csv", index=False)
    dq.to_csv(out / "data_quality_SAMPLE.csv", index=False)

    summary = {
        "project": "P70 Healthcare Appointment No-Show & Clinic "
                   "Operations Pack",
        "client_sample": "Indus Care Clinic (fictional)",
        "data_label": "SAMPLE - synthetic, seed 70, not real client work",
        "period": "2026-01-01 to 2026-06-30",
        "raw_rows": int(len(raw)),
        "clean_appointments": int(len(clean)),
        "quarantined_rows": int(len(quar)),
        "headline": headline,
        "late_arrivals": {
            "attended": int(len(attended)),
            "late_over_5min": int(len(late)),
            "late_rate_pct": round(100 * len(late) / len(attended), 4),
            "mean_late_minutes": round(float(late["late_minutes"].mean()), 2)
            if len(late) else 0.0},
        "utilisation": {
            "roster_minutes": roster_min,
            "booked_minutes": booked_min,
            "used_minutes": used_min,
            "booked_utilisation_pct": round(100 * booked_min / roster_min, 4),
            "used_utilisation_pct": round(100 * used_min / roster_min, 4)},
        "revenue": {
            "collected_fee_pkr": int(attended["fee_pkr"].sum()),
            "revenue_lost_no_show_pkr": headline["revenue_lost_pkr"],
            "fee_value_cancelled_pkr": int(
                clean.loc[clean["status"] == "cancelled", "fee_pkr"].sum())},
        "reminder_analysis": reminder,
        "overbooking": {
            "session_capacity_slots": 20,
            "p_show": round(p_show, 6),
            "recommended_overbook_slots": rec_k,
            "rule": "largest overbook with P(overflow >= 2) <= 10%",
            "table": ob.to_dict("records")},
        "verification_checks": 0,
    }
    (out / "clinic_operations_summary_SAMPLE.json").write_text(
        json.dumps(summary, indent=2) + "\n")
    return summary


if __name__ == "__main__":
    s = build()
    print(s["clean_appointments"], "clean,",
          s["headline"]["no_show_rate_pct"], "% no-show")
