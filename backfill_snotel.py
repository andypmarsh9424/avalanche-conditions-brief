'''
1. Build water year function
'''
from datetime import datetime

def format_api_date(date_str):
    # SNOTEL API requires 'yyyy-MM-dd HH:mm' or 'MM/dd/yyyy HH:mm' format
    formatted_year = datetime.fromisoformat(date_str).strftime("%m/%d/%Y %H:%M")
    return formatted_year

def create_water_year(wy):
    year_start_date = '10-01'
    year_end_date = '09-30'
    start_year = wy - 1
    begin = format_api_date(f"{start_year}-{year_start_date}")
    end = format_api_date(f"{wy}-{year_end_date}")
    return wy, begin, end

def build_wy(current_year: int, look_back_years: int):
    start_year = current_year - look_back_years
    end_year = current_year + 1 # Add 1 for range() to account for current year
    water_years = []
    for year in range(start_year, end_year):
        wy_dates = create_water_year(year)
        water_years.append(wy_dates)
    return water_years


if __name__ == "__main__":
    print(build_wy(2026, 10))



