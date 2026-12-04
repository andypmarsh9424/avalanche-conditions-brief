# Colorado Avalanche Conditions Brief

> **Disclaimer:** This is a personal data project, not an avalanche forecast. Always check the official [CAIC forecast](https://avalanche.state.co.us/) before traveling in avalanche terrain.

## Problem
The Colorado Avalanche Information Center (CAIC) publishes a daily avalanche forecast for each backcountry zone. The forecast says how dangerous a zone is today, but it doesn't make it easy to see how conditions are trending, or which observations are behind the change. Someone planning tomorrow's terrain has to piece that together from the forecast, public field reports and weather station data, spread across several pages.

## User
A backcountry skier planning the next day's terrain.

## Question it helps answer
Which zones are trending worse, which are worth watching, and what's driving it.

## What the brief shows, per zone
- **Snowpack changes** from NRCS SNOTEL stations: new snow over 24 and 72 hours, and change in snow water equivalent (SWE).
- **Recent avalanche activity and signs of instability** (cracking, collapsing) from CAIC field reports.
- **The trend over the past 7 days**, so a zone getting worse stands out before it peaks.
- **Links back to the observations** behind every flag.

## What "better" looks like
- One page instead of several sources.
- Every flag can be traced to the data behind it.
- Updated automatically every day.
- Quick enough for a morning conditions check.

## How to run
1. `python -m venv .venv` 
2. `.venv\Scripts\activate` (Windows) or `source .venv/bin/activate` (Mac/Linux)
3. `pip install -r requirements.txt` (Python 3.11, no API key needed)
4. Optional: edit stations_seed.csv to change which SNOTEL stations are tracked (ID, name, county, reason)
5. `python build_stations.py` 
6. Check the newest file in logs/stations/build_stations_<timestamp>.json; "status" should be SUCCESS
7. `python ingest_snotel.py`
8. Check the newest file in logs/snotel/ingest_snotel_<timestamp>.json; "status" should be SUCCESS. ERROR doesn't always mean a crash. Stale or missing data also logs ERROR, so check stale_entries / missing_entries / exceptions.

## Out of scope
Not a forecast and not safety advice. No accident or fatality data.

## Status
- **COMPLETED**
  - Repo and seed file
  - Station pipeline: validates the seed file, fetches metadata from the AWDB API with count checks and failure handling, writes stations.csv 
  - Run logs: each run writes a JSON log to logs/ with status, counts sent/returned/written, and any errors
  - SNOTEL ingest pipeline: reads the stations file, fetches the last 7 days of data from the AWDB API for select elements with count checks and failure handling, writes: snotel_readings_[timestamp].csv, ingest_snotel_[timestamp].json (logs), snotel_response_[timestamp].json (raw API response)
- **IN PROGRESS**
  - build_stations.py loose ends: raw response saving, unknown-ID handling
- **NOT STARTED**
  - SNOTEL backfill
  - CAIC observations pull
  - Data cleaning + issues log
  - Zone trend flags
  - Warning-sign extraction from field reports, via LLM
  - App, publicly hosted, with a daily refresh

## How I built this
I designed and coded this project myself, using Claude as a coach, code reviewer and syntax reference.

## Data sources
- **CAIC**: avalanche observations and field reports, from the [Avalanche Explorer](https://forecasts.avalanche.state.co.us/explorer/)
- **NRCS SNOTEL**: daily snowpack readings, via the [AWDB REST API](https://wcc.sc.egov.usda.gov/awdbRestApi/swagger-ui/index.html)

## Data Notes
- **NRCS SNOTEL**: SNOTEL values are provisional and subject to revision 

## Known limits
- **Gaps inside the window aren't caught yet.** The freshness check only looks at the latest date for each series, so a missing day mid-week still passes as vetted. A completeness check comes with the backfill.
- **Late revisions older than 7 days are missed.** NRCS can revise readings after the fact; each run only re-pulls the last 7 days.
- **Outputs are local only.** Files are written to data/ and logs/ on the machine that runs the script. Where they're stored long term gets decided when the daily refresh is deployed.
- **Errors stop the run on purpose.** If the API response changes shape or a file can't be written, the run logs the error and stops instead of skipping ahead. No CSV is written for a failed run; the raw response is kept if it was already saved, to help debug.
- - **Job 1 is run by hand.** If the API returns a station ID that isn't in the seed file, Job 1 stops with a `KeyError` before writing `stations.csv`, so the last good file is kept. Handling this is deferred until Job 1 runs on a schedule.
