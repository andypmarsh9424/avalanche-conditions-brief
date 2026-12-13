CREATE OR REPLACE TABLE snotel_readings AS
SELECT * REPLACE (CAST(date as DATE) as date)
FROM raw_snotel_readings;
