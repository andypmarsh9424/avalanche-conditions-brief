CREATE OR REPLACE TABLE snotel_readings AS
SELECT * REPLACE (
CAST(date as DATE) as date,
strptime(fetched_at, '%Y-%m-%d_%H%M%S') as fetched_at
)
FROM raw_snotel_readings;
