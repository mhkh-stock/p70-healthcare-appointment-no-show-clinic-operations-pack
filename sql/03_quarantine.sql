-- Data-quality quarantine summary (SAMPLE).
SELECT reason, COUNT(*) AS rows_quarantined
FROM quarantine
GROUP BY reason
ORDER BY rows_quarantined DESC, reason;

SELECT COUNT(*) AS total_quarantined FROM quarantine;
