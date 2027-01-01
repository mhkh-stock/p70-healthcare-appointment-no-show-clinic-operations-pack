-- No-show analysis (SAMPLE). No-show rate denominator excludes
-- cancellations: no_show / (attended + no_show).

-- Headline counts
SELECT COUNT(*) AS clean_appointments,
       SUM(status = 'attended') AS attended,
       SUM(status = 'no_show') AS no_shows,
       SUM(status = 'cancelled') AS cancellations,
       ROUND(100.0 * SUM(status = 'no_show')
             / SUM(status IN ('attended', 'no_show')), 4)
           AS no_show_rate_pct,
       SUM(CASE WHEN status = 'no_show' THEN fee_pkr ELSE 0 END)
           AS revenue_lost_pkr
FROM appointments;

-- By department
SELECT department,
       COUNT(*) AS booked,
       SUM(status = 'no_show') AS no_shows,
       ROUND(100.0 * SUM(status = 'no_show')
             / SUM(status IN ('attended', 'no_show')), 4)
           AS no_show_rate_pct,
       SUM(CASE WHEN status = 'no_show' THEN fee_pkr ELSE 0 END)
           AS revenue_lost_pkr
FROM appointments
GROUP BY department
ORDER BY no_show_rate_pct DESC;

-- By booking channel
SELECT channel,
       COUNT(*) AS booked,
       ROUND(100.0 * SUM(status = 'no_show')
             / SUM(status IN ('attended', 'no_show')), 4)
           AS no_show_rate_pct
FROM appointments
GROUP BY channel
ORDER BY no_show_rate_pct DESC;

-- By lead-time band
SELECT CASE WHEN lead_days = 0 THEN '0 (same day)'
            WHEN lead_days <= 3 THEN '1-3 days'
            WHEN lead_days <= 7 THEN '4-7 days'
            WHEN lead_days <= 14 THEN '8-14 days'
            ELSE '15+ days' END AS lead_band,
       COUNT(*) AS booked,
       ROUND(100.0 * SUM(status = 'no_show')
             / SUM(status IN ('attended', 'no_show')), 4)
           AS no_show_rate_pct
FROM appointments
GROUP BY lead_band
ORDER BY MIN(lead_days);

-- Reminder effect (booked >= 1 day ahead only; same-day walk-ins
-- cannot receive a reminder, so they are excluded for fairness)
SELECT reminder_sent,
       COUNT(*) AS booked,
       SUM(status = 'no_show') AS no_shows,
       ROUND(100.0 * SUM(status = 'no_show')
             / SUM(status IN ('attended', 'no_show')), 4)
           AS no_show_rate_pct
FROM appointments
WHERE lead_days >= 1
GROUP BY reminder_sent;
