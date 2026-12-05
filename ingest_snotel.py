import csv
import requests
from datetime import date, timedelta, datetime
import json
import os

AWDB_URL = 'https://wcc.sc.egov.usda.gov/awdbRestApi/services/v1/data'
ELEMENTS = ['WTEQ', 'SNWD', 'PREC', 'PRCPSA', 'TMAX', 'TMIN']

# File path
raw_dir = 'data/raw/snotel'
log_dir = 'logs/snotel'
output_dir = 'data/vetted/snotel'

# Fieldnames
csv_fields = ['station_triplet', 'element_code', 'date', 'value', 'status', 'run_time']

def save_json(data, folder, prefix, run_time):
    os.makedirs(folder, exist_ok=True)
    path = f"{folder}/{prefix}_{run_time}.json"
    with open(path, 'w') as f:
        json.dump(data, f, indent=2)
    return path

def write_csv(rows, folder, prefix, run_time,fieldnames):
    os.makedirs(folder, exist_ok=True)
    path = f"{folder}/{prefix}_{run_time}.csv"
    with open(path, 'w', newline='') as csvfile:
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    return path

def flatten_readings(data, look_up, run_time):
    output = []
    for station in data:
        for element in station['data']:
            code = element['stationElement']['elementCode']
            triplet = station['stationTriplet']
            key = (triplet, code)
            for reading in element['values']:
                date = reading['date']
                value = reading['value']
                status = look_up[key]
                output.append({"station_triplet": triplet, "element_code": code, "date": date, "value": value, "status": status, "run_time": run_time})
    return output

def log_status(stale_list, missing_data_list, exceptions_list):
    return "SUCCESS" if not any([stale_list, missing_data_list, exceptions_list]) else "ERROR"

def build_triplets(station_id, state="CO", network="SNTL"):
    return f"{station_id}:{state}:{network}"

def get_l7d():
    return date.today() - timedelta(days=7)

def get_l1d():
    return date.today() - timedelta(days=1)

def date_match(response_date):
    check_date = get_l1d()
    return str(response_date) == str(check_date)

def fetch_snotel(triplets, begindate, enddate):
    str_begin = begindate.isoformat()
    str_end = enddate.isoformat()
    payload = {
        "stationTriplets": ",".join(triplets),
        "elements": ELEMENTS,
        "beginDate": str_begin,
        "endDate": str_end
    }
    response = requests.get(AWDB_URL, params=payload, timeout=10)
    response.raise_for_status()
    return response.json()

def main():
    # 1. Read in stations.csv
    with open('stations.csv', newline='') as csvfile:
        reader = csv.DictReader(csvfile)
        stations = [row for row in reader]

    # 2. Build Triplets
    triplets = [
        build_triplets(row['station_id'])
        for row in stations
    ]

    # 3. Stage begin and end date
    begin_date = get_l7d()
    end_date = get_l1d()

    error_log_api = []
    vetted_response = []
    missing_data = []
    exceptions_log = []
    run_time = datetime.now().strftime('%Y-%m-%d_%H%M%S')


    sent_station_count = len(triplets)
    sent_element_count = len(ELEMENTS)
    expected = sent_station_count * sent_element_count
    raw_path = None
    vetted_count = None
    missing_count = None
    stale_count = None
    vetted_path = None
    look_up = {}

    try:
        api_response = fetch_snotel(triplets, begin_date, end_date)
        # Write api response in json format
        raw_path = save_json(api_response, raw_dir, 'snotel_response', run_time)
        for station in api_response:
            for element in station['data']:
                code = element['stationElement']['elementCode']
                value = element['values']
                key = (station['stationTriplet'], code)
                if len(value) == 0:
                    missing_data.append({'stationTriplet': station['stationTriplet'], "code": code, 'reason': 'no data provided for trailing 7 days'})
                else:
                    latest_date = value[-1]['date']
                    if not date_match(latest_date):
                        error_log_api.append({"code": code, "stationTriplet": station['stationTriplet'],
                                              "reason": "latest available data for this element does not match expected",
                                              "returned": latest_date, "expected": str(get_l1d())})
                        look_up[key] = 'stale'
                    else:
                        vetted_response.append({"stationTriplet": station['stationTriplet'], "code": code, "values": value})
                        look_up[key] = 'vetted'

        stale_count = len(error_log_api)
        vetted_count = len(vetted_response)
        missing_count = len(missing_data)

        # Write CSV within try block
        output_response = flatten_readings(api_response, look_up, run_time)
        vetted_path = write_csv(output_response, output_dir, "snotel_readings", run_time, csv_fields)

    except requests.exceptions.Timeout:
        exceptions_log.append({"reason": "response timed out"})
    except requests.exceptions.RequestException as e:
        exceptions_log.append({"reason": f"error encountered: {e}"})
    except KeyError as e:
        exceptions_log.append({"reason": f"{type(e).__name__}: {e}"})
    except OSError as e:
        exceptions_log.append({"reason": f"{type(e).__name__}: {e}"})

    # Write logs
    status = log_status(error_log_api, missing_data,exceptions_log)
    run_logs = {
        "run_time": run_time,
        "status": status,
        "expected": expected,
        "vetted": vetted_count,
        "stale": stale_count,
        "missing": missing_count,
        "stale_entries": error_log_api,
        "missing_entries": missing_data,
        "exceptions": exceptions_log,
        "vetted_path": vetted_path,
        "raw_path": raw_path
    }

    log_path = save_json(run_logs,log_dir, 'ingest_snotel',run_time)
    print(f"RUN STATUS: {status} | LOG PATH: {log_path} | VETTED: {vetted_count} | STALE: {stale_count} | MISSING: {missing_count}")

if __name__ == "__main__":
    main()