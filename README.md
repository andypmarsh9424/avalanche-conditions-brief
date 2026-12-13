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
Data, logs and stations.csv are not committed, so a fresh clone generates them. Run in this order: Job 1 writes stations.csv, which Job 2 and the backfill both read.
1. python -m venv .venv
2. .venv\Scripts\activate (Windows) or source .venv/bin/activate (Mac/Linux)
3. pip install -r requirements.txt (Python 3.11, no API key needed)
4. Optional: edit stations_seed.csv to change which SNOTEL stations are tracked (ID, name, county, reason)
5. Job 1: python build_stations.py 
6. Check the newest file in logs/stations/build_stations_<timestamp>.json; "status" should be SUCCESS 
7. Job 2 (daily): python ingest_snotel.py 
8. Check the newest file in logs/snotel/ingest_snotel_<timestamp>.json; "status" should be SUCCESS. ERROR doesn't always mean a crash. Stale or missing data also logs ERROR, so check stale_entries / missing_entries / exceptions. 
9. Backfill (history + current water year): python backfill_snotel.py. The first full run makes 96 API calls (88 backfill + 8 current year), about 3 minutes with a 1-second pause between calls. Later runs skip existing backfill files and only refetch the 8 current-year files. It ends by printing the completeness check (below) for backfill and for the current year.
10. Check the newest files in logs/snotel/backfill/ and logs/snotel/current/; "status" should be SUCCESS in both. ERROR means a fetch failed or a file is missing: check exceptions.
11. Tests: pytest

## Backfill
backfill_snotel.py pulls the full history for each tracked station, one water year at a time (October 1 to September 30), from WY2016 through the last complete water year (WY2026).
- One raw file per station per water year, saved as returned by the API: data/raw/snotel/backfill/<station>_CO_SNTL_WY<year>.json. 8 stations × 11 water years = 88 files.
- Current water year: every run also grabs October 1 through yesterday into data/raw/snotel/current/<station>_CO_SNTL_WY<year>.json. These files are never skipped; they're overwritten each run so recent days pick up late SNOTEL revisions. This deliberately overlaps the daily ingest's 7-day window so neither job depends on the other's timing. When the data layer combines them, a reading is keyed by station + element + date and the most recent pull wins.
- Rerunnable. An existing backfill file is skipped, so a rerun only fetches what's missing.
- A failed fetch is skipped. The error is recorded in the run log (station, water year, reason) and the run moves to the next file. The completeness check then lists that file as missing, and a rerun fills it in. A failed save stops the run, since that points to a disk or path problem rather than a single bad response.
- DRY_RUN (top of the script) defaults to False, so a fresh clone fetches real data with no code edits. Set it to True to print each planned call (water year, dates, station, file path) without calling the API. Existing backfill files are skipped before this check. Current-year files are never skipped, so a dry run always prints those 8 calls. On a dry run, both run logs are printed instead of saved.

## Completeness check
After the fetch, the script checks every file: for each station, element and water year, it counts the days with a reading (a non-null value) against the expected days: 365 or 366 for a backfill water year, or October 1 through yesterday for the current year. It prints one summary line per scope, then only the exceptions, then any missing files:
```
88 of 88 files present, 528 elements checked, 416 complete, 112 with gaps
709:CO:SNTL, WY2016, TMAX, 327 days
...
```

Gaps are reported, not filled and not treated as errors. A missing reading is a fact about the data, not a bug in the code. Later steps show gaps as gaps rather than estimating values.
Each run also writes a JSON log per scope (logs/snotel/backfill/ and logs/snotel/current/) with run time, status (SUCCESS only when no fetch failed and no file is missing), expected and returned files, the count of elements below 100% coverage, and any fetch errors.

## Out of scope
Not a forecast and not safety advice. No accident or fatality data.

## Status
- **COMPLETED**
  - Repo and seed file
  - Station pipeline: validates the seed file, fetches metadata from the AWDB API with count checks and failure handling, writes stations.csv 
  - Run logs: each run writes a JSON log to logs/ with status, counts sent/returned/written, and any errors
  - SNOTEL ingest pipeline: reads the stations file, fetches the last 7 days of data from the AWDB API for select elements with count checks and failure handling, writes: snotel_readings_[timestamp].csv, ingest_snotel_[timestamp].json (logs), snotel_response_[timestamp].json (raw API response)
  - SNOTEL backfill: WY2016–WY2026 for all tracked stations (88 raw files), plus the current water year (WY2027 to date, refetched each run), with completeness checks, JSON run logs and unit tests
- **IN PROGRESS**
  - CAIC observations pull
- **NOT STARTED**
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
- **Snow data is nearly complete; temperature is the weak spot.** Across 88 station-years (WY2016–WY2026), snow water equivalent (WTEQ) has no missing days and snow depth (SNWD) has 6. Of the 112 element-years with gaps, 99 are temperature (TMAX/TMIN). Most gaps are 1–3 days.
- **Station 709's temperature sensor was largely out in WY2016–WY2018.** TMAX is missing 327, 317 and 207 days in those years; TMIN is missing 211, 193 and 51. Coverage is close to complete from WY2019 on. Temperature history for this station should be read with that in mind.
- **PREC and PRCPSA are different measures.** In the data, PREC is a running total for the water year (it starts near zero on October 1 and climbs), so a single day's precipitation is the difference from the day before. PRCPSA is a per-day value. Don't add up PREC across days.

## Known limits
- **The daily ingest doesn't catch gaps inside its window** Its freshness check only looks at the latest date for each series, so a missing day mid-week still passes as vetted. The backfill has a full completeness check; the daily ingest doesn't yet. 
- **Late revisions older than 7 days are missed by the daily ingest.** The current-year fetch re-pulls from October 1 on every run, so the raw files catch them, but they aren't merged in until the data layer applies the dedupe rule.
- **Outputs are local only.** Files are written to data/ and logs/ on the machine that runs the script. Where they're stored long term gets decided when the daily refresh is deployed.
- **Errors stop the daily run on purpose.** If the API response changes shape or a file can't be written, the run logs the error and stops instead of skipping ahead. No CSV is written for a failed run; the raw response is kept if it was already saved, to help debug.
- **No retries on transient errors.** A temporary server error (HTTP 503) skips that station until the next run. 
- **Current-year files are overwritten each run.** If a fetch fails, the previous run's file stays and counts as returned in the log; status and exceptions still flag the failure. 
- **A failed save** stops the run before either log is written. 
- **The backfill exits normally even when a log says ERROR.** Fix before the refresh is scheduled.
- **Job 1 is run by hand.** If the API returns a station ID that isn't in the seed file, Job 1 stops with a `KeyError` before writing `stations.csv`, so the last good file is kept. Handling this is deferred until Job 1 runs on a schedule.
