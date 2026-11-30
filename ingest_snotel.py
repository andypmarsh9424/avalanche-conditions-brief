import csv
import requests
from datetime import date, timedelta, datetime
import json
import os

def build_triplets(station_id, state="CO", network="SNTL"):
    return f"{station_id}:{state}:{network}"

def get_l7d():
    return date.today() - timedelta(days=7)

def get_l1d():
    return date.today() - timedelta(days=1)

def date_match(response_date):
    check_date = date.today() - timedelta(days=1)
    if str(response_date) == str(check_date):
        return True
    else:
        return False

# 1. Read in stations.csv
with open('stations.csv', newline='') as csvfile:
    reader = csv.DictReader(csvfile)
    stations = []
    for index, row in enumerate(reader, start=2):
        stations.append(row)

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

# 4. API Requests
url = 'https://wcc.sc.egov.usda.gov/awdbRestApi/services/v1/data'
payload = {'stationTriplets': ",".join(triplets),
           'elements': ['WTEQ', 'SNWD', 'PREC', 'PRCPSA', 'TMAX', 'TMIN'],
           'beginDate': begin_date,
           'endDate': end_date
           }

try:
    response = requests.get(url, params=payload, timeout=10)
    response.raise_for_status()
    run_time = datetime.now().strftime('%Y-%m-%d_%H%M%S')
    api_response = response.json()
    # Write api response in json format
    os.makedirs('data/raw/snotel', exist_ok=True)
    with open(f'data/raw/snotel/snotel_response_{run_time}.json', 'w') as f:
        json.dump(api_response, f, indent=2)
    for station in api_response:
        for element in station['data']:
            code = element['stationElement']['elementCode']
            value = element['values']
            if len(value) == 0:
                missing_data.append({'stationTriplet': station['stationTriplet'], "code": code, 'reason': 'no data provided for trailing 7 days'})
            else:
                latest_date = value[-1]['date']
                if date_match(latest_date) == False:
                    error_log_api.append({"code": code, "stationTriplet": station['stationTriplet'],
                                          "reason": "latest available data for this element does not match expected",
                                          "returned": latest_date, "expected": str(get_l1d())})
                else:
                    vetted_response.append({"stationTriplet": station['stationTriplet'], "code": code, "values": value})

except requests.exceptions.Timeout:
    exceptions_log.append({"reason": "response timed out"})
except requests.exceptions.RequestException as e:
    exceptions_log.append({"reason": f"error encountered: {e}"})

print(vetted_response)
print(error_log_api)
print(missing_data)
print(exceptions_log)




