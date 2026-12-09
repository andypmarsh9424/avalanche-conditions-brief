from backfill_snotel import create_water_year, build_wy, days_in_wy, check_file_coverage
from datetime import date
import json


def test_create_water_year():
    result = create_water_year(2016)
    assert result == (2016, date(2015, 10, 1), date(2016, 9, 30))


def test_build_wy_length():
    result = len(build_wy(2026, 10))
    assert result == 11


def test_build_wy_bounds():
    water_years = build_wy(2026, 10)
    first_wy = water_years[0][0]
    last_wy = water_years[-1][0]
    assert first_wy == 2016
    assert last_wy == 2026

def test_days_in_wy():
    non_leap_year = days_in_wy(2026)
    leap_year = days_in_wy(2024)
    century_non_leap = days_in_wy(2100)
    assert non_leap_year == 365
    assert leap_year == 366
    assert century_non_leap == 365


def test_check_file_coverage(tmp_path):
    test_path = tmp_path / "test.json"
    test_list = [
        {
            "stationTriplet": "335:CO:SNTL",
            "data": [
                {
                    "stationElement": {"elementCode": "PRCPSA"},
                    "values": [
                        {"date": "2016-10-01", "value": 0.0},
                        {"date": "2016-10-02", "value": None},
                        {"date": "2016-10-03"},
                        {"date": "2016-10-04", "value": 4.2},
                    ],
                }
            ],
        }
    ]
    test_path.write_text(json.dumps(test_list))
    test = check_file_coverage(test_path, 4, 2016)
    assert test == [{"station": '335:CO:SNTL', "code": 'PRCPSA', "expected_days": 4, "returned": 2, "wy": 2016}]

