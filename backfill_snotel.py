'''
1. Build water year function
2. Fetch SNOTEL data by WY, looping through station and elements
3. Build coverage functions
'''
from datetime import date, timedelta
import csv
import json
from time import sleep
import requests
from pathlib import Path
from ingest_snotel import fetch_snotel

DRY_RUN = False
BACKFILL_DIR = Path("data/raw/snotel/backfill")
LAST_COMPLETE_WY = 2026
LOOK_BACK_YEARS = 10
CURRENT_DIR = Path("data/raw/snotel/current")
CURRENT_DAY = date.today() - timedelta(days=1) # Less one day to account for data lag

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

def check_backfill_coverage(stations, water_years):
    missing_file = []
    backfill_coverage = []
    for wy, begin, end in water_years:
        expected_days = days_in_wy(wy)
        for station in stations:
            triplet, path = build_file_helper(station, BACKFILL_DIR, wy)
            if not path.exists():
                missing_file.append(path)
                continue
            backfill_coverage.extend(check_file_coverage(path, expected_days, wy))
    return backfill_coverage, missing_file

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

def date_diff(begin, end):
    delta = end - begin
    return delta.days + 1 #add 1 to account for true length of time

def fetch_and_save(triplet, wy, begin, end, path):
    sleep(1)
    try:
        api_response = fetch_snotel([triplet], begin, end)
    except requests.exceptions.RequestException as e:
        print({"reason": f"error encountered: {e}, {triplet}, {wy}"})
        return False
    try:
        with open(path, 'w') as f:
            json.dump(api_response, f, indent=2)
    except OSError as e:
        print({"reason": f"{type(e).__name__}: {e}"})
        raise
    return True

def main():
    BACKFILL_DIR.mkdir(parents=True, exist_ok=True)
    CURRENT_DIR.mkdir(parents=True, exist_ok=True)
    stations = read_stations('stations.csv')
    water_years = build_wy(LAST_COMPLETE_WY, LOOK_BACK_YEARS)
    expected_files = len(stations) * len(water_years)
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
            fetch_and_save(triplet, wy, begin, end, path)
    # Current WY loop
    wy_ytd,begin_ytd, end_ytd = build_ytd_wy(CURRENT_DAY)
    for station in stations:
        triplet, path = build_file_helper(station, CURRENT_DIR, wy_ytd)
        if DRY_RUN:
            print(wy_ytd, begin_ytd, end_ytd, path)
            continue
        fetch_and_save(triplet, wy_ytd, begin_ytd, end_ytd, path)
    backfill_coverage, missing_files = check_backfill_coverage(stations, water_years)
    below_100 = check_below_100(backfill_coverage)
    report_coverage(expected_files, backfill_coverage, missing_files, below_100)


if __name__ == "__main__":
    main()