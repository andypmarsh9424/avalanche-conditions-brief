from pathlib import Path
import duckdb

DB_PATH = Path("data/avalanche.duckdb")
SQL_LOGIC = Path("sql/stg_snotel_readings.sql")

# Read in SQL Logic
transform = SQL_LOGIC.read_text()

con = duckdb.connect(str(DB_PATH))
con.execute(transform)
con.close()