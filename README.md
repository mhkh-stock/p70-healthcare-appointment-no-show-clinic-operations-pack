# P70 — Healthcare Appointment No-Show & Clinic Operations Pack: why do patients not show up, what does it cost, and how much should we overbook?

**Client (SAMPLE):** Indus Care Clinic — fictional Pakistani family
clinic · **Data:** 14,710 clean appointments (1 Jan–30 Jun 2026),
6 departments, 10 doctors · **Status: SAMPLE delivery on DEMO data**
**Tools:** Python (pandas) · SQLite SQL · Excel live formulas ·
reportlab · matplotlib
**Deliverable:** no-show analysis by department / doctor / channel /
lead time / visit type / age / distance, a reminder-effect estimate
with significance test, confidence interval and an honest
confounding discussion, slot utilisation, revenue lost to no-shows
in PKR, an exact-binomial overbooking policy simulation, quantified
recommendations, and a data-quality quarantine — as CSVs + summary
JSON + `outputs/clinic_operations_workbook_SAMPLE.xlsx` (live-formula
dashboard) + `outputs/clinic_operations_report_SAMPLE.pdf` + 4 charts
+ rerunnable pipeline with an independent verification suite
(103,098 checks)

> ⚠️ **What this is and is not.** Indus Care Clinic is a fictional
> clinic and every number comes from synthetic data (seed 70) with
> openly planted drivers: longer lead time, no reminder, first
> visits, greater distance, age 18–30, online/referral booking and
> Mondays all raise no-show probability. Reminder assignment is
> deliberately confounded (follow-ups and phone/WhatsApp bookings
> get reminders more often) so the analysis has to handle it
> honestly. Planted defects (duplicate IDs, invalid status, missing
> doctor, negative duration/fee, booked-after-slot, future-dated
> slots, unknown department) are quarantined openly. This is never
> claimed as real client work and no real patient is described.

Every headline is computed three ways — pandas, the SQL in `sql/`
run against the SQLite database, and a plain dict-loop
recomputation in `src/checks.py` — plus hand-computed variant
inputs (lead-band boundaries, two-proportion test on known values,
overbooking binomial edges).

## Business question it answers

> "How many booked patients never arrive, who are they, what revenue
> and capacity do we lose, do reminders actually help, and how many
> extra patients can we safely book into a session?"

## Findings (computed from the SAMPLE data)

- **Scale & data quality:** 14,798 raw rows → **14,710** clean
  appointments after quarantining **88** planted defective rows
  (every one recovered exactly, verified against the planted-defects
  log). Attended 11,259, no-shows 2,482, cancellations 969.
- **Headline no-show rate: 18.06%** (no-show ÷ attended + no-show;
  cancellations, 6.59% of bookings, are excluded from that rate and
  reported separately). Late arrivals over 5 minutes: 14.14% of
  attended, mean 15.5 minutes late.
- **Revenue lost: PKR 6,293,500** in no-show fees over six months,
  against PKR 28,254,000 collected; cancelled slots represent a
  further PKR 2,458,500 of fee value.
- **Utilisation:** booked slots fill 59.15% of roster minutes;
  attended slots use only **45.25%** — no-shows and unbooked slots
  leave over half of paid doctor time idle.
- **Lead time is the strongest visible driver:** no-show rises from
  8.62% same-day → 16.58% (1–3 days) → 20.80% (4–7) → 25.56% (8–14)
  → **29.73% at 15+ days**. Cancellation rate also climbs with lead
  time (4.77% → 12.70%).
- **Reminders:** among bookings made ≥1 day ahead (11,505), the
  reminder group no-shows at **17.80%** vs **29.12%** without — a
  raw gap of **−11.31 percentage points** (95% CI −13.20 to −9.43,
  z = −12.67, p ≈ 9×10⁻³⁷). **Honest caveat:** reminders were not
  assigned randomly in this SAMPLE data, so part of the raw gap is
  patient mix, not the reminder. The gap survives lead-band
  stratification (e.g. 25.71% vs 40.08% at 15+ days), but a short
  randomised reminder trial is the right way to get a causal number
  before scaling spend.
- **Segments:** worst channel referral (28.86%), then online portal
  (23.52%); walk-ins lowest (8.62%). First visits 22.60% vs
  follow-ups 15.28%. Age 18–30 worst (22.57%); 10+ km distance
  22.30% vs 16.53% under 2 km. Dental has the highest department
  rate (20.21%); Dermatology loses the most PKR (2,051,000) because
  of volume × fee. Doctor rates range 16.46%–20.21% — mostly
  patient-mix, not doctor effect; do not rank doctors on this alone.
- **Overbooking:** exact binomial model for a 20-slot session at
  show probability 0.765. Booking +4 extra slots raises expected
  filled slots from 15.25 to 18.09 while P(overflow of 2+ patients)
  stays at 5.25% (rule: ≤10%); +5 breaks the rule (12.19%).
  **Recommendation: overbook +4 per 20-slot session**, reviewed
  monthly. Assumptions (independence, equal show probability,
  cancellations count as not showing) are stated in `docs/method.md`.

## Recommendations (quantified, in `outputs/recommendations_SAMPLE.csv`)

1. Remind every booking made ≥1 day ahead; run a 4-week randomised
   reminder trial to measure the true causal effect.
2. Shorten the booking horizon / confirm 15+ day bookings 48h ahead.
3. Overbook +4 slots per 20-slot session; review monthly.
4. Focus first on Dental (highest rate) and Dermatology (largest
   PKR loss).
5. Waitlist backfill for cancellations; same-day confirmation for
   online-portal and referral bookings.

## How to run

```bash
pip install -r requirements.txt
cd src && python run_all.py   # data -> metrics -> charts -> workbook
                              # -> report -> checks (must be all green)
```

## Structure

```
data/raw/        appointments_SAMPLE.csv + planted_defects_SAMPLE.csv
data/processed/  induscare_SAMPLE.db (SQLite, rebuildable, not uploaded)
sql/             00_schema.sql, 01_no_show.sql,
                 02_utilisation_revenue.sql, 03_quarantine.sql
src/             generate_data.py, metrics.py, charts.py,
                 build_workbook.py, build_report.py, checks.py, run_all.py
outputs/         clean/quarantine/segment/monthly/doctor/overbooking/
                 recommendations/data-quality CSVs, summary JSON,
                 workbook, PDF report, 4 charts (all _SAMPLE)
docs/            data_dictionary.md, method.md
```

## Limitations

Synthetic SAMPLE data with planted drivers — the numbers demonstrate
method, not any real clinic. The reminder gap is associational, not
causal. The overbooking model assumes independent patients with one
shared show probability and treats cancellations as not showing;
real sessions need segment-level show rates and a waitlist policy.
Doctor comparisons are unadjusted for patient mix. See
`docs/method.md`.
