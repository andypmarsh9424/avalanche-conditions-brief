from backfill_snotel import create_water_year, build_wy


def test_create_water_year():
    result = create_water_year(2016)
    assert result == (2016, '10/01/2015 00:00', '09/30/2016 00:00')


def test_build_wy_length():
    result = len(build_wy(2026, 10))
    assert result == 11


def test_build_wy_bounds():
    water_years = build_wy(2026, 10)
    first_wy = water_years[0][0]
    last_wy = water_years[-1][0]
    assert first_wy == 2016
    assert last_wy == 2026