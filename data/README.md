# Data (SAMPLE)

All data in this project is **SAMPLE synthetic data** for the
fictional Indus Care Clinic, generated deterministically by
`src/generate_data.py` (seed 70). No real patient, doctor or clinic
is described.

- `raw/appointments_SAMPLE.csv` — 14,798 raw appointment rows,
  1 Jan–30 Jun 2026, including 88 planted defective rows.
- `raw/planted_defects_SAMPLE.csv` — log of the 88 planted defects
  (row_uid, defect type) so the quarantine can be verified exactly.
- `processed/induscare_SAMPLE.db` — SQLite database built by
  `src/metrics.py` from `sql/00_schema.sql` (clean appointments,
  quarantine, roster capacity). Rebuildable; not uploaded to GitHub.

Column definitions: `docs/data_dictionary.md`.
