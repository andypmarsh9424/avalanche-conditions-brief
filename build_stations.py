import csv
import requests
from datetime import datetime as dt
import json
import os

def save_json(data, folder, prefix, run_time):
    os.makedirs(folder, exist_ok=True)
    path = f"{folder}/{prefix}_{run_time}.json"
    with open(path, 'w') as f:
        json.dump(data, f, indent=2)
    return path

def is_digit(seed_id):
    return seed_id.isdigit()

def stripped_id(seed_id):
    return seed_id.strip()

def build_triplets(station_id, state="CO", network="SNTL"):
    return f"{station_id}:{state}:{network}"

def log_status(api_errors, seed_id_errors):
    if api_errors == 0 and seed_id_errors == 0:
        return "SUCCESS"
    else:
        return "ERROR"

# Read in stations_seed.csv
# Validate seed rows
# Build triplets (see function above)
# Call /stations once with all triplets
# Check stations returned matches stations sent
# Write stations.csv
# Write logs

raw_dir = 'data/raw/stations'
log_dir = 'logs/stations'

def main():
    # 1. Read in stations_seed.csv
    with open('stations_seed.csv', newline='') as csvfile:
        reader = csv.DictReader(csvfile)
        clean_stations = []
        error_log_stations_id = []
        seen_id = set()
        for index, row in enumerate(reader, start=2):
            # 2. Validate seed rows
            clean_id = stripped_id(row['station_id'])
            if clean_id == "":
                error_log_stations_id.append({"row": index, "value": clean_id, "reason": "blank value"})
            elif not is_digit(clean_id):
                error_log_stations_id.append({"row": index, "value": clean_id, "reason": "not a number"})
            elif clean_id in seen_id:
                error_log_stations_id.append({"row": index, "value": clean_id, "reason": "duplicate id"})
            else:
                seen_id.add(clean_id)
                row['station_id'] = clean_id
                clean_stations.append(row)

    # Call /stations once with all triplets
    triplets = [
        build_triplets(
            row['station_id'],
        )
        for row in clean_stations
    ]

    url = "https://wcc.sc.egov.usda.gov/awdbRestApi/services/v1/stations"
    payload = {"stationTriplets": ",".join(triplets)}



    error_log_api = []
    station_id_misaligned = []
    run_time = dt.now().strftime('%Y-%m-%d_%H%M%S')


    # Default values for values
    response_check = None
    rows_written = 0
    csv_written = False
    raw_path = None

    try:
        response = requests.get(url, params=payload, timeout=10)
        response.raise_for_status()
        # Check stations returned matches stations sent
        api_response = response.json()
        raw_path=save_json(api_response, raw_dir, 'snotel_stations', run_time)
        response_check =len(api_response)
        if response_check == 0:
            # log if API provides no stations
            error_log_api.append(
                {"reason": "No stations sent back by the API", "sent": len(clean_stations),
                 "returned": response_check, "triplets": payload['stationTriplets']})
        elif response_check > 0 and response_check != len(clean_stations):
            # If an id that was sent was not returned AND we did get a response, log it
            error_log_api.append({"reason": "Response count does not match clean stations count", "sent": len(clean_stations), "returned": response_check, "triplets": payload['stationTriplets']})
            returned_ids = []
            sent_ids = []
            for api_station in api_response:
                returned_ids.append(api_station['stationId'])
            for sent_station in clean_stations:
                sent_ids.append(sent_station['station_id'])
            misaligned_id = list(set(sent_ids) - set(returned_ids))
            station_id_misaligned.extend(misaligned_id)

        # Prep for stations.csv
        look_up = {}
        for station in clean_stations:
            look_up.update({station['station_id']: station})
        station_output = []
        for station in api_response:
            station_dict = {
                "station_name": station['name'],
                "station_id": look_up[station['stationId']]['station_id'],
                "elevation_ft": round(station['elevation']),
                "latitude": station['latitude'],
                "longitude": station['longitude'],
                "county": station['countyName'],
                "caic_zone": "",
                "reason": look_up[station['stationId']]['reason']
            }
            station_output.append(station_dict)

        # Write stations.csv - if no stations are returned, do not overwrite last successful load
        if len(station_output) > 0:
            with open('stations.csv', 'w', newline='') as csvfile:
                fieldnames = ['station_name','station_id','elevation_ft','latitude','longitude','county','caic_zone','reason']
                writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
                writer.writeheader()
                writer.writerows(station_output)
                csv_written = True
                rows_written = len(station_output)
    except requests.exceptions.Timeout:
        error_log_api.append({"reason": "Request timed out"})
    except requests.exceptions.RequestException as e:
        error_log_api.append({"reason": "request failed", "detail": str(e)})
    except OSError as e:
        error_log_api.append({"reason": f"{type(e).__name__}: {e}"})

    # Write logs
    status = log_status(len(error_log_api), len(error_log_stations_id))
    run_logs = {
        "timestamp": run_time,
        "status": status,
        "seed_rows_clean": len(clean_stations),
        "sent": len(clean_stations),
        "returned": response_check,
        "rows_written": rows_written,
        "csv_written": csv_written,
        "errors_api": error_log_api,
        "errors_seed": error_log_stations_id,
        "missing_ids": station_id_misaligned,
        "raw_path": raw_path
    }

    log_path = save_json(run_logs, log_dir, 'build_stations', run_time)

    print(f"{status}: log written to {log_path}")

if __name__ == "__main__":
    main()