from pathlib import Path
import duckdb

DB_PATH = Path("data/avalanche.duckdb")

con = duckdb.connect(str(DB_PATH))
con.execute("""
CREATE OR REPLACE TABLE raw_caic_avalanches AS
SELECT * FROM read_csv('data/raw/caic/caic-avalanche-records-2026-12-13.csv', all_varchar=True);
""")
con.close()