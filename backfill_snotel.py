'''
1. Build water year function
2. Fetch SNOTEL data by WY, looping through station and elements
3. Build coverage functions
'''
from datetime import date, timedelta, datetime
import csv
import json
from time import sleep
import requests
from pathlib import Path
from ingest_snotel import fetch_snotel, save_json
import duckdb
import pandas as pd

DRY_RUN = False
BACKFILL_DIR = Path("data/raw/snotel/backfill")
LAST_COMPLETE_WY = 2026
LOOK_BACK_YEARS = 10
CURRENT_DIR = Path("data/raw/snotel/current")
CURRENT_DAY = date.today() - timedelta(days=1) # Less one day to account for data lag
RUN_TIME = datetime.now().strftime('%Y-%m-%d_%H%M%S')
LOG_DIR_BF = Path("logs/snotel/backfill")
LOG_DIR_CY = Path("logs/snotel/current")
DB_PATH = Path("data/avalanche.duckdb")

def create_water_year(wy):
    begin = date(wy - 1, 10, 1)
    end = date(wy, 9, 30)
    return wy, begin, end

def days_in_wy(wy):
    _, begin, end = create_water_year(wy)
    delta = end - begin
    return delta.days + 1 #add 1 to account for true length of time

def build_wy(current_year: int, look_back_years: int):
    start_year = current_year - look_back_years
    end_year = current_year + 1 # Add 1 for range() to account for current year
    water_years = []
    for year in range(start_year, end_year):
        wy_dates = create_water_year(year)
        water_years.append(wy_dates)
    return water_years

def build_ytd_wy(current_day):
    wy = current_day.year + 1 if current_day.month >= 10 else current_day.year
    begin = date(wy - 1, 10, 1)
    end = current_day
    return wy, begin, end

def read_stations(data):
    with open(data, newline='') as csvfile:
        reader = csv.DictReader(csvfile)
        snotel_stations = [row for row in reader]
    return snotel_stations

def build_triplet(station_id, state='CO', station='SNTL'):
    return f"{station_id}:{state}:{station}"

def check_file_coverage(path, expected_days, wy):
    backfill_coverage = []
    with open(path) as f:
        saved_response = json.load(f)
        for station in saved_response:
            for element in station['data']:
                readings = 0
                code = element['stationElement']['elementCode']
                for entry in element['values']:
                    if entry.get('value') is not None:
                        readings += 1
                backfill_coverage.append(
                    {"station": station['stationTriplet'], "code": code, "expected_days": expected_days, "returned": readings, "wy": wy})
        return backfill_coverage

def check_backfill_coverage(stations, water_years, current_day):
    missing_file_bf = []
    backfill_coverage_bf = []
    missing_file_cy = []
    backfill_coverage_cy = []
    wy_ytd, begin_ytd, end_ytd = build_ytd_wy(current_day)
    wy_ytd_days = date_diff(begin_ytd, end_ytd)
    for wy, begin, end in water_years:
        expected_days = days_in_wy(wy)
        for station in stations:
            triplet, path = build_file_helper(station, BACKFILL_DIR, wy)
            if not path.exists():
                missing_file_bf.append(path)
                continue
            backfill_coverage_bf.extend(check_file_coverage(path, expected_days, wy))
    for station in stations:
        triplet, path = build_file_helper(station, CURRENT_DIR, wy_ytd)
        if not path.exists():
            missing_file_cy.append(path)
            continue
        backfill_coverage_cy.extend(check_file_coverage(path, wy_ytd_days, wy_ytd))
    return backfill_coverage_bf, missing_file_bf, missing_file_cy, backfill_coverage_cy

def check_below_100(coverages):
    below_100 = []
    for coverage in coverages:
        missing_days = coverage['expected_days'] - coverage['returned']
        if missing_days > 0:
            below_100.append({"station": coverage['station'], "code": coverage['code'], "missing_days": missing_days, "wy": coverage['wy']})
    return below_100

def build_file_helper(station, base_dir, wy):
    triplet = build_triplet(station['station_id'])
    file_id = triplet.replace(":", "_")
    path = base_dir / f"{file_id}_WY{wy}.json"
    return triplet, path

def flatten_json(data, source, wy, fetched_at):
    flat_json = []
    for station in data:
        station_id = station['stationTriplet']
        for element in station['data']:
            code = element['stationElement']['elementCode']
            for reading in element['values']:
                date_value = reading['date']
                entry = reading.get('value')
                flat_json.append({"station": station_id, "source": source, "fetched_at": fetched_at, "wy": wy, "code": code, "date": date_value, "reading": entry})
    return flat_json


def report_coverage(expected_files, backfill_coverage, missing_file, below_100):
    returned_files = expected_files - len(missing_file)
    missing_coverage = len(below_100)
    elements_checked = len(backfill_coverage)
    full_coverage = elements_checked - missing_coverage
    print(f"{returned_files} of {expected_files} files present, {elements_checked} elements checked, {full_coverage} complete, {missing_coverage} with gaps")
    for station in below_100:
        print(f"{station['station']}, WY{station['wy']}, {station['code']}, {station['missing_days']} days")
    for file in missing_file:
        print(file)

def load_rows(stations, water_years, current_wy):
    rows = []
    for wy, _, _ in water_years:
        for station in stations:
            _, path = build_file_helper(station, BACKFILL_DIR, wy)
            if not path.exists():
                continue
            with open(path) as f:
                raw_data_bf = json.load(f)
            fetched_at = datetime.fromtimestamp(path.stat().st_mtime).strftime('%Y-%m-%d_%H%M%S')
            rows.extend(flatten_json(raw_data_bf, "backfill", wy, fetched_at))
    for station in stations:
        _, path = build_file_helper(station, CURRENT_DIR, current_wy)
        if not path.exists():
            continue
        with open(path) as f:
            raw_data_cy = json.load(f)
            fetched_at = datetime.fromtimestamp(path.stat().st_mtime).strftime('%Y-%m-%d_%H%M%S')
            rows.extend(flatten_json(raw_data_cy, "current", current_wy, fetched_at))
    return rows

def write_to_duckdb(rows, db_path):
    df = pd.DataFrame(rows)
    con = duckdb.connect(str(db_path))
    con.execute("""
    CREATE OR REPLACE TABLE raw_snotel_readings AS SELECT * FROM df
    """)
    con.close()
    return df

def fetch_and_save(triplet, wy, begin, end, path):
    exceptions_log = []
    sleep(1)
    try:
        api_response = fetch_snotel([triplet], begin, end)
    except requests.exceptions.Timeout:
        exceptions_log.append({"reason": "response timed out", "triplet": triplet, "WY": wy})
        return exceptions_log
    except requests.exceptions.RequestException as e:
        exceptions_log.append({"reason": str(e), "triplet": triplet, "WY": wy})
        return exceptions_log
    try:
        with open(path, 'w') as f:
            json.dump(api_response, f, indent=2)
    except OSError as e:
        exceptions_log.append({"reason": f"{type(e).__name__}: {e}"})
        raise
    return exceptions_log

def run_status(exceptions_log, missing_file):
    if len(exceptions_log) >=1 or len(missing_file) >=1:
        return "ERROR"
    else:
        return "SUCCESS"

def date_diff(begin, end):
    delta = end - begin
    return delta.days + 1

def calc_file_counts(stations, wy_range, missing_file):
    water_year_amt = len(wy_range)
    station_amt = len(stations)
    missing_amt = len(missing_file)
    expected_count = station_amt * water_year_amt
    returned_count = expected_count - missing_amt
    return expected_count, returned_count

def main():
    BACKFILL_DIR.mkdir(parents=True, exist_ok=True)
    CURRENT_DIR.mkdir(parents=True, exist_ok=True)
    stations = read_stations('stations.csv')
    water_years = build_wy(LAST_COMPLETE_WY, LOOK_BACK_YEARS)
    exceptions_log_bf = []
    exceptions_log_cy = []
    # Backfill loop
    for wy, begin, end in water_years:
        days_in_year = days_in_wy(wy)
        for station in stations:
            triplet, path = build_file_helper(station, BACKFILL_DIR, wy)
            if path.exists():
                continue
            if DRY_RUN:
                print(wy, begin, end, triplet, path, days_in_year)
                continue
            exceptions_log_bf.extend(fetch_and_save(triplet, wy, begin, end, path))
    # Current WY loop
    wy_ytd,begin_ytd, end_ytd = build_ytd_wy(CURRENT_DAY)
    for station in stations:
        triplet, path = build_file_helper(station, CURRENT_DIR, wy_ytd)
        if DRY_RUN:
            print(wy_ytd, begin_ytd, end_ytd, path)
            continue
        exceptions_log_cy.extend(fetch_and_save(triplet, wy_ytd, begin_ytd, end_ytd, path))

    # Build log data properties
    backfill_coverage_bf, missing_file_bf, missing_file_cy, backfill_coverage_cy = check_backfill_coverage(stations, water_years, CURRENT_DAY)
    below_100_bf = check_below_100(backfill_coverage_bf)
    below_100_cy = check_below_100(backfill_coverage_cy)
    expected_files_bf, returned_files_bf = calc_file_counts(stations, water_years, missing_file_bf)
    expected_files_cy, returned_files_cy = calc_file_counts(stations, [1], missing_file_cy) # hard-coded 1, len of cy backfill will always = 1
    bf_log_status = run_status(exceptions_log_bf, missing_file_bf)
    cy_log_status = run_status(exceptions_log_cy, missing_file_cy)

    # Write Backfill Logs
    log_data_bf = {
        "run_time": RUN_TIME,
        "status": bf_log_status,
        "expected_files": expected_files_bf,
        "returned_files": returned_files_bf,
        "below_100_pct_coverage_count": len(below_100_bf),
        "exceptions": exceptions_log_bf
    }
    if DRY_RUN:
        print(log_data_bf)
    else:
        save_json(log_data_bf, LOG_DIR_BF, "backfill_snotel", RUN_TIME)
        report_coverage(expected_files_bf, backfill_coverage_bf, missing_file_bf, below_100_bf)

    # Write Current Year Logs
    log_data_cy = {
        "run_time": RUN_TIME,
        "status": cy_log_status,
        "expected_files": expected_files_cy,
        "returned_files": returned_files_cy,
        "below_100_pct_coverage_count": len(below_100_cy),
        "exceptions": exceptions_log_cy
    }
    if DRY_RUN:
        print(log_data_cy)
    else:
        save_json(log_data_cy, LOG_DIR_CY, "current_snotel", RUN_TIME)
        report_coverage(expected_files_cy, backfill_coverage_cy, missing_file_cy, below_100_cy)

    # Write dataframe
    rows = load_rows(stations, water_years, wy_ytd)
    if not DRY_RUN:
        write_to_duckdb(rows, DB_PATH)

    con = duckdb.connect("data/avalanche.duckdb")
    con.sql("""
        SELECT station, COUNT(*) AS n, COUNT(*) - COUNT(reading) AS nulls
        FROM snotel_readings
        WHERE source = 'current'
        GROUP BY station, source
        ORDER BY n DESC
    """).show()
    con.close()

if __name__ == "__main__":
    main()