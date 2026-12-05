'''
1. Build water year function
'''
from datetime import date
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

def read_stations(data):
    with open(data, newline='') as csvfile:
        reader = csv.DictReader(csvfile)
        snotel_stations = [row for row in reader]
    return snotel_stations

def build_triplet(station_id, state='CO', station='SNTL'):
    return f"{station_id}:{state}:{station}"

def main():
    BACKFILL_DIR.mkdir(parents=True, exist_ok=True)
    stations = read_stations('stations.csv')
    for wy, begin, end in build_wy(LAST_COMPLETE_WY, LOOK_BACK_YEARS)[:1]:
        days_in_year = days_in_wy(wy)
        for station in stations[:1]:
            sleep(1)
            triplet = build_triplet(station['station_id'])
            file_id = triplet.replace(":","_")
            path = BACKFILL_DIR / f"{file_id}_WY{wy}.json"
            if path.exists():
                print("skip")
                continue
            if DRY_RUN:
                print(wy, begin, end, triplet, path, days_in_year)
                continue
            try:
                api_response = fetch_snotel([triplet], begin, end)
            except requests.exceptions.RequestException as e:
                print({"reason": f"error encountered: {e}, {triplet}, {wy}"})
                continue
            try:
                with open(path, 'w') as f:
                    json.dump(api_response, f, indent=2)
            except OSError as e:
                print({"reason": f"{type(e).__name__}: {e}"})
                raise

if __name__ == "__main__":
    main()