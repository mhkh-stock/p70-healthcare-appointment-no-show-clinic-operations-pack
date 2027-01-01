# Data dictionary (SAMPLE)

Source: `data/raw/appointments_SAMPLE.csv` — synthetic SAMPLE data
for fictional Indus Care Clinic, seed 70.

| Column | Type | Meaning |
|---|---|---|
| row_uid | int | Unique row id in the raw extract (defect log key) |
| appointment_id | text | Booking id, e.g. APT-000123; must be unique |
| patient_id | text | Pseudonymous patient id (SAMPLE) |
| department | text | General Medicine, Paediatrics, Gynaecology, Dental, Physiotherapy, Dermatology |
| doctor | text | Treating doctor (fictional initials) |
| slot_start | datetime | Appointment slot start |
| slot_minutes | int | Booked slot length (15/20/30 by department) |
| booked_at | datetime | When the booking was made |
| lead_days | int | Days between booking and slot (0 = same day) |
| channel | text | walk-in, phone, WhatsApp, online portal, referral |
| visit_type | text | first or follow-up |
| age_band | text | 0-17, 18-30, 31-45, 46-60, 61+ |
| distance_band | text | <2 km, 2-5 km, 5-10 km, 10+ km |
| reminder_sent | 0/1 | Reminder sent before the slot |
| status | text | attended, no_show, cancelled |
| late_minutes | int | Minutes late if attended (0 if on time / not attended) |
| fee_pkr | int | List consultation fee in PKR |

Derived in analysis: lead_band (0 same day / 1-3 / 4-7 / 8-14 / 15+
days), month, weekday, time_band (09:00-11:59 / 12:00-14:00).
Roster capacity table: doctor × working day available minutes
(Mon–Fri 300, Sat 180; closed Sunday).
