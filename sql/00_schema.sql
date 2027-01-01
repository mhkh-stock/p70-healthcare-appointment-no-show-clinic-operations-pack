-- P70 SAMPLE schema: Indus Care Clinic (fictional) appointments.
-- Clean appointments only; quarantined rows live in quarantine table.
DROP TABLE IF EXISTS appointments;
DROP TABLE IF EXISTS quarantine;
DROP TABLE IF EXISTS capacity;

CREATE TABLE appointments (
    row_uid        INTEGER PRIMARY KEY,
    appointment_id TEXT NOT NULL UNIQUE,
    patient_id     TEXT NOT NULL,
    department     TEXT NOT NULL,
    doctor         TEXT NOT NULL,
    slot_start     TEXT NOT NULL,          -- ISO datetime
    slot_minutes   INTEGER NOT NULL CHECK (slot_minutes > 0),
    booked_at      TEXT NOT NULL,
    lead_days      INTEGER NOT NULL CHECK (lead_days >= 0),
    channel        TEXT NOT NULL,
    visit_type     TEXT NOT NULL,          -- first | follow-up
    age_band       TEXT NOT NULL,
    distance_band  TEXT NOT NULL,
    reminder_sent  INTEGER NOT NULL CHECK (reminder_sent IN (0, 1)),
    status         TEXT NOT NULL
                   CHECK (status IN ('attended', 'no_show', 'cancelled')),
    late_minutes   INTEGER NOT NULL DEFAULT 0,
    fee_pkr        INTEGER NOT NULL CHECK (fee_pkr >= 0)
);

CREATE TABLE quarantine (
    row_uid        INTEGER PRIMARY KEY,
    appointment_id TEXT,
    reason         TEXT NOT NULL
);

-- Roster capacity: one row per doctor per working day.
CREATE TABLE capacity (
    doctor           TEXT NOT NULL,
    department       TEXT NOT NULL,
    work_date        TEXT NOT NULL,
    available_minutes INTEGER NOT NULL,
    PRIMARY KEY (doctor, work_date)
);

CREATE INDEX idx_appt_dept ON appointments (department);
CREATE INDEX idx_appt_doctor ON appointments (doctor);
CREATE INDEX idx_appt_status ON appointments (status);
