# LoL Draft Predictor

**Question:** how much does the draft (champion picks and bans) add to predicting professional League of Legends match outcomes, beyond team strength?

**Answer:** a little. Team strength (player-based Elo with league levels, plus player experience) explains most of what can be predicted. The draft adds about 0.004–0.006 log-loss and about 1 percentage point of accuracy, i.e. 4–6% of the total gain over a constant guess. At Worlds 2026 no gain from the draft could be detected (110 games).

| held-out test, 17 Sep – 15 Nov 2026 | log-loss | accuracy |
|---|---|---|
| constant (Blue side win rate) | 0.692 | 52.5% |
| team strength | 0.598 | 66.1% |
| team strength + draft | **0.594** | **67.2%** |

Draft gain on the test: −0.0036 log-loss, 95% interval −0.0097 to +0.0025 (series bootstrap). The same direction as on validation (−0.0060) and an earlier control period (−0.0054). The evaluation plan was written down before the test was opened ([notebook 05](notebooks/05_modele.ipynb), [notebook 06](notebooks/06_test.ipynb)).

Model: logistic regression on four point-in-time features: team rating, player experience, champion strength (results above what the rating expected, with old patches fading out) and champion counters. Every prediction can be split into map side, team strength, champions and counters.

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
python -m pytest                        # unit tests (ratings, draft features, model)
cd dbt && dbt build                     # staging + marts + data-quality tests
python -m src.champions data/raw/ddragon/champion_16.22.1.json   # champion profiles -> data/champions.csv (once)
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

Match data: [Oracle's Elixir](https://oracleselixir.com/). Champion classes and attack range: Riot's [Data Dragon](https://developer.riotgames.com/docs/lol#data-dragon) (`champion.json`, version 16.22.1, saved in `data/raw/ddragon/`).

LoL Draft Predictor isn't endorsed by Riot Games and doesn't reflect the views or opinions of Riot Games or anyone officially involved in producing or managing Riot Games properties. Riot Games, and all associated properties are trademarks or registered trademarks of Riot Games, Inc.
