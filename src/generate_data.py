"""Generate SAMPLE appointment data for Indus Care Clinic (fictional).

Deterministic, seed 70. Six months (1 Jan - 30 Jun 2026) of booked
slots across 6 departments / 10 doctors. No-show probability is a
logistic function of planted drivers: lead time, reminder sent,
first vs follow-up visit, distance band, age band, booking channel,
day/time. Cancellations and late arrivals are planted separately.
A small set of defects is planted on top and logged in
planted_defects_SAMPLE.csv so the quarantine can be verified exactly.
"""
import csv
import math
import random
from datetime import date, datetime, time, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SEED = 70
START, END = date(2026, 1, 1), date(2026, 6, 30)

# dept -> (slot minutes, fee PKR, slot-fill probability)
DEPARTMENTS = {
    "General Medicine": (15, 1500, 0.64),
    "Paediatrics": (15, 2000, 0.61),
    "Gynaecology": (20, 3000, 0.59),
    "Dental": (30, 4000, 0.54),
    "Physiotherapy": (30, 2500, 0.51),
    "Dermatology": (15, 3500, 0.56),
}
DOCTORS = {  # fictional, initials only
    "General Medicine": ["Dr. A. Raza", "Dr. S. Iqbal"],
    "Paediatrics": ["Dr. M. Tariq", "Dr. H. Aslam"],
    "Gynaecology": ["Dr. F. Noor", "Dr. R. Akhtar"],
    "Dental": ["Dr. B. Shah"],
    "Physiotherapy": ["Dr. K. Mehmood"],
    "Dermatology": ["Dr. N. Fatima", "Dr. O. Farooq"],
}
CHANNELS = ["walk-in", "phone", "WhatsApp", "online portal", "referral"]
CHANNEL_W = [0.22, 0.30, 0.26, 0.14, 0.08]
AGE_BANDS = ["0-17", "18-30", "31-45", "46-60", "61+"]
DISTANCE_BANDS = ["<2 km", "2-5 km", "5-10 km", "10+ km"]


def logistic(x):
    return 1.0 / (1.0 + math.exp(-x))


def working_days():
    d = START
    while d <= END:
        if d.weekday() < 6:  # Mon-Sat; clinic closed Sunday
            yield d
        d += timedelta(days=1)


def session_minutes(d):
    return 180 if d.weekday() == 5 else 300  # Sat 09:00-12:00, else 09:00-14:00


def generate():
    rng = random.Random(SEED)
    rows = []
    uid = 0
    for d in working_days():
        for dept, (slot_min, fee, fill_p) in DEPARTMENTS.items():
            for doctor in DOCTORS[dept]:
                n_slots = session_minutes(d) // slot_min
                for s in range(n_slots):
                    if rng.random() > fill_p:
                        continue
                    uid += 1
                    slot_start = datetime.combine(
                        d, time(9, 0)) + timedelta(minutes=s * slot_min)
                    channel = rng.choices(CHANNELS, CHANNEL_W)[0]
                    if channel == "walk-in":
                        lead_days = 0
                    elif channel == "referral":
                        lead_days = rng.randint(3, 21)
                    else:
                        lead_days = int(rng.expovariate(1 / 5.0)) + 1
                        lead_days = min(lead_days, 30)
                    booked_at = slot_start - timedelta(
                        days=lead_days, hours=rng.randint(0, 8))
                    visit_type = "first" if rng.random() < 0.38 else "follow-up"
                    age_band = rng.choices(
                        AGE_BANDS, [0.18, 0.27, 0.26, 0.18, 0.11])[0]
                    if dept == "Paediatrics":
                        age_band = "0-17"
                    distance = rng.choices(
                        DISTANCE_BANDS, [0.34, 0.33, 0.21, 0.12])[0]
                    # Reminder assignment is NOT random: follow-ups and
                    # phone/WhatsApp bookings get reminders more often.
                    # This plants confounding the analysis must handle.
                    if lead_days == 0:
                        reminder = 0
                    else:
                        p_rem = 0.55
                        if visit_type == "follow-up":
                            p_rem += 0.20
                        if channel in ("phone", "WhatsApp"):
                            p_rem += 0.12
                        if channel == "online portal":
                            p_rem -= 0.15
                        reminder = 1 if rng.random() < p_rem else 0
                    # Planted no-show drivers (logistic).
                    logit = -2.05
                    logit += 0.55 * math.log1p(lead_days) / math.log(31) * 2
                    logit -= 0.60 * reminder
                    logit += 0.38 if visit_type == "first" else 0.0
                    logit += {"<2 km": 0.0, "2-5 km": 0.12,
                              "5-10 km": 0.30, "10+ km": 0.48}[distance]
                    logit += {"0-17": 0.05, "18-30": 0.32, "31-45": 0.10,
                              "46-60": -0.08, "61+": -0.18}[age_band]
                    logit += {"walk-in": -0.85, "phone": 0.0, "WhatsApp": 0.05,
                              "online portal": 0.28, "referral": 0.15}[channel]
                    if d.weekday() == 0:
                        logit += 0.18  # Monday effect
                    if slot_start.hour >= 12:
                        logit += 0.12  # late-session effect
                    p_cancel = 0.045 + 0.004 * lead_days
                    r = rng.random()
                    if r < p_cancel:
                        status = "cancelled"
                    elif rng.random() < logistic(logit):
                        status = "no_show"
                    else:
                        status = "attended"
                    late_minutes = 0
                    if status == "attended" and rng.random() < 0.14:
                        late_minutes = rng.randint(6, 25)
                    rows.append({
                        "row_uid": uid,
                        "appointment_id": f"APT-{uid:06d}",
                        "patient_id": f"PAT-{rng.randint(1, 6500):05d}",
                        "department": dept,
                        "doctor": doctor,
                        "slot_start": slot_start.isoformat(sep=" "),
                        "slot_minutes": slot_min,
                        "booked_at": booked_at.isoformat(sep=" "),
                        "lead_days": lead_days,
                        "channel": channel,
                        "visit_type": visit_type,
                        "age_band": age_band,
                        "distance_band": distance,
                        "reminder_sent": reminder,
                        "status": status,
                        "late_minutes": late_minutes,
                        "fee_pkr": fee,
                    })
    clean_n = len(rows)
    defects = []  # (row_uid, defect_type)

    def add_defect(mutator, defect_type, base=None):
        nonlocal uid
        uid += 1
        row = dict(base or rng.choice(rows[:clean_n]))
        row["row_uid"] = uid
        mutator(row)
        rows.append(row)
        defects.append({"row_uid": uid, "defect_type": defect_type,
                        "appointment_id": row["appointment_id"]})

    # Planted defects: each breaks exactly one quarantine rule.
    for _ in range(18):  # exact duplicate of an existing appointment_id
        base = rng.choice(rows[:clean_n])
        add_defect(lambda r: None, "duplicate_appointment_id", base=base)
    for i in range(12):
        add_defect(lambda r, i=i: r.update(
            appointment_id=f"APT-BAD{i:03d}", status="did_not_come"),
            "invalid_status")
    for i in range(10):
        add_defect(lambda r, i=i: r.update(
            appointment_id=f"APT-NEG{i:03d}", slot_minutes=-15),
            "non_positive_slot_minutes")
    for i in range(12):
        add_defect(lambda r, i=i: r.update(
            appointment_id=f"APT-MD{i:03d}", doctor=""),
            "missing_doctor")
    for i in range(10):
        add_defect(lambda r, i=i: r.update(
            appointment_id=f"APT-FUT{i:03d}",
            slot_start="2026-07-15 10:00:00",
            booked_at="2026-06-20 10:00:00", lead_days=25),
            "future_dated_slot")
    for i in range(8):
        add_defect(lambda r, i=i: r.update(
            appointment_id=f"APT-FEE{i:03d}", fee_pkr=-500),
            "negative_fee")
    for i in range(10):
        def neg_lead(r, i=i):
            slot = datetime.fromisoformat(r["slot_start"])
            r.update(appointment_id=f"APT-LEAD{i:03d}",
                     booked_at=(slot + timedelta(days=2)).isoformat(sep=" "),
                     lead_days=-2)
        add_defect(neg_lead, "booked_after_slot")
    for i in range(8):
        add_defect(lambda r, i=i: r.update(
            appointment_id=f"APT-DEPT{i:03d}", department="Cardiology"),
            "unknown_department")

    rng.shuffle(rows)
    raw = ROOT / "data/raw/appointments_SAMPLE.csv"
    with raw.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    led = ROOT / "data/raw/planted_defects_SAMPLE.csv"
    with led.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["row_uid", "defect_type",
                                          "appointment_id"])
        w.writeheader()
        w.writerows(sorted(defects, key=lambda x: x["row_uid"]))
    return {"raw_rows": len(rows), "planted_defects": len(defects)}


if __name__ == "__main__":
    print(generate())
