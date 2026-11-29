import csv
import requests
from datetime import date, timedelta, datetime
import json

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
last_value_date = []
missing_data = []

# 4. API Requests
url = 'https://wcc.sc.egov.usda.gov/awdbRestApi/services/v1/data'
payload = {'stationTriplets': ",".join(triplets),
           'elements': 'WTEQ',
           'beginDate': begin_date,
           'endDate': end_date
           }

try:
    response = requests.get(url, params=payload, timeout=10)
    response.raise_for_status()
    api_response = response.json()
    for station in api_response:
        if len(station['data'][0]['values']) == 0:
            missing_data.append({'stationTriplet': station['stationTriplet'], 'reason': 'no data provided for trailing 7 days'})
        else:
            last_value_date.append({"stationTriplet":station['stationTriplet'], "latestDate": station['data'][0]['values'][-1]['date']})
    for record in last_value_date:
        if not date_match(record['latestDate']):
            error_log_api.append({"reason": "latest returned date does not match expected", "station": record['stationTriplet'], "returned": record['latestDate'], "expected": str(get_l1d())})

except requests.exceptions.Timeout:
    print("timeout")
except requests.exceptions.RequestException as e:
    print(e)

print(len(last_value_date))
print(len(error_log_api))
print(len(missing_data))




