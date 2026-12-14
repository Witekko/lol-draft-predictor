# LoL Draft Predictor

**Question:** how much does the draft (champion picks and bans) add to predicting professional League of Legends match outcomes, beyond team strength?

*Work in progress. Results will appear here.*

## Plan

See [PLAN.md](PLAN.md) (in Polish).

## Setup

```bash
py -3.14 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

## Run the pipeline

```bash
python -m src.download 2024 2025 2026   # Oracle's Elixir CSVs -> data/raw
python -m src.ingest                    # CSV -> Parquet -> data/processed/lol.duckdb
python -m pytest                        # unit tests of the rating code
cd dbt && dbt build                     # staging + marts + data-quality tests
```

## Structure

```
data/raw/        downloaded match data (not in git)
data/processed/  Parquet / DuckDB (not in git)
dbt/             SQL transformations (staging -> marts)
src/             Python: download, ratings, features, models
notebooks/       exploration and model evaluation
tests/           pytest
app/             Streamlit dashboard
```

## Data and disclaimer

Match data: [Oracle's Elixir](https://oracleselixir.com/).

LoL Draft Predictor isn't endorsed by Riot Games and doesn't reflect the views or opinions of Riot Games or anyone officially involved in producing or managing Riot Games properties. Riot Games, and all associated properties are trademarks or registered trademarks of Riot Games, Inc.
