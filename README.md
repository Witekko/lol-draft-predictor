# LoL Draft Predictor

**Question:** how much does the draft (champion picks and bans) add to predicting professional League of Legends match outcomes, beyond team strength?

**Answer:** a little. Team strength (player-based Elo with league levels, plus player experience) explains most of what can be predicted. The draft adds about 0.004–0.006 log-loss and about 1 percentage point of accuracy, i.e. 4–6% of the total gain over a constant guess. At Worlds 2026 no gain from the draft could be detected (110 games).

| held-out test, 17 Sep – 15 Nov 2026 | log-loss | accuracy |
|---|---|---|
| constant (Blue side win rate) | 0.692 | 52.5% |
| team strength | 0.598 | 66.1% |
| team strength + draft | **0.594** | **67.2%** |

Draft gain on the test: −0.0036 log-loss, 95% interval −0.0097 to +0.0025 (series bootstrap). The same direction as on validation (−0.0060) and an earlier control period (−0.0054). The evaluation plan was written down before the test was opened ([notebook 05](notebooks/05_modele.ipynb), [notebook 06](notebooks/06_test.ipynb)).

When does the draft matter? It moves the chance by 5+ points in about 1 game in 4, and by 8+ points in about 1 game in 10. In those 8+ games the side with the better draft had about 46% from team strength alone, about 56% after the draft, and actually won 59% (validation, 624 games) and 56% (test, 87 games), so large draft shifts are real.

The draft matters most in close games within a league. In league games (no cups, no international events) where team strength gives the favourite at most 55%, accuracy goes from 52.7% to 56.5% on validation (965 games; log-loss gain −0.010, 95% interval −0.018 to −0.003, about 3 times the gain in lopsided games). On the test: 50.5% → 55.7% (97 games, too few to confirm on their own).

Model: logistic regression on four point-in-time features: team rating, player experience, champion strength (results above what the rating expected, with old patches fading out) and champion counters. Every prediction can be split into map side, team strength, champions and counters.

A longer write-up of the results (in Polish): [PODSUMOWANIE.md](PODSUMOWANIE.md).

## Dashboard

```bash
python -m src.predict               # tables for the app -> app/data/ (needs the database, ~20 s)
streamlit run app/streamlit_app.py  # opens the dashboard
```

Pages: the answer, a draft simulator (two teams, ten champions, Blue's chance and where it comes from), match predictions since April 2026 with a breakdown per game, team ranking, champion strength, and model performance (log-loss, calibration, by league group, by how close the teams are, and whole series before the draft: the number to compare with bookmakers' pre-match odds). Each prediction in the match table comes from a model trained only on games before its period. The app reads only `app/data/`, not the database.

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
python -m pytest                        # unit tests (ratings, draft features, model, simulator)
cd dbt && dbt build                     # staging + marts + data-quality tests
python -m src.predict                   # dashboard tables -> app/data/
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
app/             Streamlit dashboard (reads app/data/, built by src.predict)
```

## Data and disclaimer

Match data: [Oracle's Elixir](https://oracleselixir.com/). Champion classes, attack range and the champion icons in the dashboard: Riot's [Data Dragon](https://developer.riotgames.com/docs/lol#data-dragon) (`champion.json`, version 16.22.1, saved in `data/raw/ddragon/`).

LoL Draft Predictor isn't endorsed by Riot Games and doesn't reflect the views or opinions of Riot Games or anyone officially involved in producing or managing Riot Games properties. Riot Games, and all associated properties are trademarks or registered trademarks of Riot Games, Inc.
