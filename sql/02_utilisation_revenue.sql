-- Slot utilisation and revenue (SAMPLE).
-- Booked utilisation = booked slot minutes / roster minutes.
-- Used utilisation   = attended slot minutes / roster minutes.

SELECT (SELECT SUM(available_minutes) FROM capacity)
           AS roster_minutes,
       SUM(slot_minutes) AS booked_minutes,
       SUM(CASE WHEN status = 'attended' THEN slot_minutes ELSE 0 END)
           AS used_minutes,
       ROUND(100.0 * SUM(slot_minutes)
             / (SELECT SUM(available_minutes) FROM capacity), 4)
           AS booked_utilisation_pct,
       ROUND(100.0 * SUM(CASE WHEN status = 'attended'
                              THEN slot_minutes ELSE 0 END)
             / (SELECT SUM(available_minutes) FROM capacity), 4)
           AS used_utilisation_pct,
       SUM(CASE WHEN status = 'attended' THEN fee_pkr ELSE 0 END)
           AS collected_fee_pkr,
       SUM(CASE WHEN status = 'no_show' THEN fee_pkr ELSE 0 END)
           AS revenue_lost_no_show_pkr,
       SUM(CASE WHEN status = 'cancelled' THEN fee_pkr ELSE 0 END)
           AS fee_value_cancelled_pkr
FROM appointments;

-- Monthly trend
SELECT substr(slot_start, 1, 7) AS month,
       COUNT(*) AS booked,
       ROUND(100.0 * SUM(status = 'no_show')
             / SUM(status IN ('attended', 'no_show')), 4)
           AS no_show_rate_pct,
       SUM(CASE WHEN status = 'no_show' THEN fee_pkr ELSE 0 END)
           AS revenue_lost_pkr
FROM appointments
GROUP BY month
ORDER BY month;

-- Doctor scorecard
SELECT doctor, department,
       COUNT(*) AS booked,
       ROUND(100.0 * SUM(status = 'no_show')
             / SUM(status IN ('attended', 'no_show')), 4)
           AS no_show_rate_pct,
       ROUND(100.0 * SUM(status = 'cancelled') / COUNT(*), 4)
           AS cancellation_rate_pct,
       SUM(CASE WHEN status = 'no_show' THEN fee_pkr ELSE 0 END)
           AS revenue_lost_pkr
FROM appointments
GROUP BY doctor, department
ORDER BY no_show_rate_pct DESC;
