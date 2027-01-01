# Method (SAMPLE)

## Data generation (openly planted)
Synthetic SAMPLE data, seed 70, fictional Indus Care Clinic.
14,710 clean appointments over 1 Jan–30 Jun 2026 are generated
slot-by-slot from doctor rosters (Mon–Fri 09:00–14:00, Sat
09:00–12:00, closed Sunday), so appointments never overlap and
utilisation is coherent. No-show probability is logistic in planted
drivers: lead time (+), reminder sent (−), first visit (+),
distance (+), age 18–30 (+), online portal / referral channel (+),
walk-in (−), Monday (+), late session (+). Cancellations rise with
lead time; 14% of attended patients arrive 6–25 minutes late.
88 defects are planted (duplicates, invalid status, missing doctor,
negative duration/fee, booked-after-slot, future-dated slot,
unknown department) and logged in
`data/raw/planted_defects_SAMPLE.csv`.

## Cleaning / quarantine
Rules applied in fixed order, first failing rule is the reason:
duplicate appointment_id → invalid status → unknown department →
missing doctor → non-positive slot minutes → negative fee →
booked after slot → future-dated slot (after 30 Jun 2026).
`src/checks.py` verifies the quarantine recovers exactly the 88
planted rows, no more, no fewer.

## Definitions
- **No-show rate** = no_show / (attended + no_show). Cancellations
  are excluded because a cancelled slot can be backfilled; the
  cancellation rate (cancelled / all booked) is reported alongside.
- **Revenue lost** = sum of list fees on no-show appointments.
  No discounts, partial payments or insurance in the SAMPLE.
- **Utilisation**: booked = booked slot minutes / roster minutes;
  used = attended slot minutes / roster minutes.
- **Late arrival**: attended with late_minutes > 5.

## Reminder effect — and why it is not causal here
Measured only on bookings made ≥1 day ahead (same-day walk-ins
cannot receive a reminder; including them would bias the comparison).
Two-proportion z-test with 95% CI for the difference. **Confounding:**
reminder assignment in the SAMPLE data depends on visit type and
channel (follow-ups and phone/WhatsApp bookings get reminders more
often), and those groups also no-show less for other reasons. So the
raw −11.31 pp gap overstates the reminder's own effect. A lead-band
stratified table is provided; the gap persists within every band,
which is reassuring but still not proof. The honest recommendation
is a 4-week randomised reminder trial (randomise reminder vs none
among eligible bookings, pre-register the outcome) to measure the
causal effect before spending on reminder infrastructure. The same
warning applies to any real clinic extract where reminders were not
randomised.

## Overbooking simulation — assumptions stated
Exact binomial model for a 20-slot session: book 20 + k patients,
each shows independently with probability p_show = attended / all
booked (0.765 in the SAMPLE). Cancellations count as not showing,
which is conservative (in reality early cancellations can be
backfilled, raising effective show rate). Independence and a single
shared p_show are simplifications: real show rates vary by segment
(lead time, channel), and correlated shocks (weather, transport
strikes) fatten the overflow tail. Recommendation rule, stated not
hidden: largest k with P(overflow ≥ 2 patients) ≤ 10% → k = 4 in
the SAMPLE. A real clinic should re-run this per department/session
size with its own segment show rates, decide its overflow tolerance
(waiting-room capacity, doctor overtime cost), and review monthly.

## Verification
Every headline is computed three ways: pandas (`metrics.py`), SQL
(`sql/`, run on the SQLite DB), and plain dict loops (`checks.py`)
from the raw CSV. Checks also cover quarantine = planted defects,
overbooking math recomputed from `math.comb`, hand-computed variant
inputs (lead-band boundaries, two-proportion known values), workbook
live formulas, PDF/chart existence, and SAMPLE labelling.

## Limitations
Synthetic data demonstrates method, not any real clinic. Doctor
comparisons are unadjusted for patient mix — ranking doctors on raw
no-show rate would be unfair and is explicitly not recommended.
Fees are list prices; collected revenue in reality differs. No
clinical outcomes, wait-time or patient-satisfaction data.
