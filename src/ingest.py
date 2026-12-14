"""Convert raw Oracle's Elixir CSVs to Parquet and register them in DuckDB.

Usage:
    python -m src.ingest

Result:
    data/processed/matches_<year>.parquet   one file per raw CSV
    data/processed/lol.duckdb               database with view raw.matches over all Parquet files
"""
import re
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
PROCESSED_DIR = ROOT / "data" / "processed"
DB_PATH = PROCESSED_DIR / "lol.duckdb"

# Columns whose automatic type detection is wrong:
# patch "16.20" would become the number 16.2 (= 16.02 ordering problem).
FORCED_TYPES = {"patch": "VARCHAR", "gameid": "VARCHAR", "playerid": "VARCHAR", "teamid": "VARCHAR"}


def csv_to_parquet(csv_path: Path) -> Path:
    year = re.match(r"(\d{4})_", csv_path.name).group(1)
    out = PROCESSED_DIR / f"matches_{year}.parquet"
    con = duckdb.connect()
    con.execute(
        f"""
        COPY (
            SELECT *, '{csv_path.name}' AS source_file
            FROM read_csv(?, header = true, sample_size = -1, types = {FORCED_TYPES})
        ) TO '{out.as_posix()}' (FORMAT parquet)
        """,
        [str(csv_path)],
    )
    return out


def build_database():
    con = duckdb.connect(str(DB_PATH))
    con.execute("CREATE SCHEMA IF NOT EXISTS raw")
    pattern = (PROCESSED_DIR / "matches_*.parquet").as_posix()
    con.execute(
        f"CREATE OR REPLACE VIEW raw.matches AS "
        f"SELECT * FROM read_parquet('{pattern}', union_by_name = true)"
    )
    rows, games = con.execute("SELECT count(*), count(DISTINCT gameid) FROM raw.matches").fetchone()
    con.close()
    return rows, games


def main():
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    csvs = sorted(RAW_DIR.glob("*_LoL_esports_match_data_from_OraclesElixir.csv"))
    if not csvs:
        raise SystemExit(f"No CSV files in {RAW_DIR}. Run: python -m src.download 2024 2025 2026")
    for csv_path in csvs:
        out = csv_to_parquet(csv_path)
        print(f"{csv_path.name} -> {out.name} ({out.stat().st_size / 1e6:.1f} MB)")
    rows, games = build_database()
    print(f"raw.matches: {rows} rows, {games} games")


if __name__ == "__main__":
    main()
