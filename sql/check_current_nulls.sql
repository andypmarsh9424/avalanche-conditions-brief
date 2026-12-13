SELECT station, COUNT(*) AS n, COUNT(*) - COUNT(reading) AS nulls
FROM snotel_readings
WHERE source = 'current'
GROUP BY station, source
ORDER BY n DESC