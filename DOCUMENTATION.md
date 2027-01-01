# P70 Documentation — Healthcare Appointment No-Show & Clinic Operations Pack (SAMPLE)

## Purpose
Show a clinic owner/manager where booked capacity leaks (no-shows,
cancellations, late arrivals), what it costs in PKR, whether
reminders help, and how much overbooking is safe — from one
appointment extract, with every number reproducible.

## Inputs
One appointment-level CSV (`data/raw/appointments_SAMPLE.csv` in this
SAMPLE; a real engagement would use the clinic's booking-system
export mapped to the same columns — see `docs/data_dictionary.md`).
Roster capacity is derived from doctor working days/sessions
(Mon–Fri 09:00–14:00, Sat 09:00–12:00 in the SAMPLE).

## Pipeline
1. `src/generate_data.py` — deterministic SAMPLE data (seed 70),
   planted drivers + 88 planted defects with a defects log.
2. `src/metrics.py` — quarantine (first failing rule), SQLite load
   (`sql/00_schema.sql`), all metrics, segment/monthly/doctor
   tables, reminder analysis, overbooking simulation, summary JSON.
3. `src/charts.py` — 4 matplotlib charts.
4. `src/build_workbook.py` — Excel workbook, live-formula dashboard.
5. `src/build_report.py` — PDF report (reportlab).
6. `src/checks.py` — independent verification (dict-loop
   recomputation from raw CSV, quarantine = planted defects exactly,
   SQL vs Python, overbooking math, variant inputs, file checks).
7. `src/run_all.py` — runs everything, records the check count,
   rebuilds workbook/report, final checks must be all green.

## Definitions (short version; full detail in docs/method.md)
- No-show rate = no_show / (attended + no_show). Cancellations are
  excluded from that denominator and reported as their own rate.
- Reminder effect measured only on bookings made ≥1 day ahead.
- Booked utilisation = booked slot minutes / roster minutes;
  used utilisation = attended slot minutes / roster minutes.
- Revenue lost = sum of fees on no-show appointments (list fee;
  no partial-payment or insurance adjustment in the SAMPLE).
- Overbooking: exact binomial, 20-slot session, p_show = attended /
  all booked, rule P(overflow ≥ 2) ≤ 10%.

## Outputs
See README "Structure". All output filenames carry `_SAMPLE`.

## Honest limits
SAMPLE synthetic data, fictional clinic (Indus Care Clinic), never
real client work. Reminder effect is associational (confounded
assignment). Overbooking assumes independent patients with a shared
show probability. Doctor rates are unadjusted for patient mix.
