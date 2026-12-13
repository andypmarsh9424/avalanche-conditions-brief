SELECT station, date, code, COUNT(*)
FROM snotel_readings
GROUP BY station, date, code
HAVING COUNT(*) > 1