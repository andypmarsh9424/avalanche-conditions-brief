from backfill_snotel import create_water_year, build_wy, days_in_wy
from datetime import date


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