SELECT source, COUNT(*) as n, COUNT(*) - COUNT(reading) AS nulls
FROM snotel_readings
GROUP BY source
