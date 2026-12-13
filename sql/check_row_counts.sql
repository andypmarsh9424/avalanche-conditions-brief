SELECT station, source, COUNT(*)
FROM snotel_readings
GROUP BY station, source
