"""Shared settings: paths and the time split. One place, so every notebook uses the same split."""
from pathlib import Path

from src.leagues import REGIONAL_GAPS, league_start

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "data" / "processed" / "lol.duckdb"

# Time split (by game date, never by the `year` column, which is the season).
TRAIN_END = "2026-03-31"
VAL_START, VAL_END = "2026-04-01", "2026-09-16"
TEST_START, TEST_END = "2026-09-17", "2026-11-15"  # contains Worlds 2026; opened once, at the end

# Top-level international events: the only games that connect regions directly.
INTERNATIONAL_LEAGUES = ["WLDs", "MSI", "EWC", "FST"]

# Cups and events where teams from several leagues meet. Playing there does not change
# a team's home league. Everything not listed here is treated as a home league.
CROSS_LEAGUE_EVENTS = INTERNATIONAL_LEAGUES + [
    "EM", "ASI", "AC", "CCWS", "WLRQ", "WSCI", "LTA", "AM", "AmCh", "KeSPA Cup",
    "CDF", "CT", "IC", "HW", "USP", "EBLPA", "GLLPA", "NLC Aurora Open",
]

# Rating chosen on validation in stage 3, part B (notebook 03b). Used by all later stages.
RATING_PARAMS = {
    "unit": "player", "k": 32, "k_new": 2,
    "league_k": 8, "new_unit": "league", "new_offset": -125,
    "league_start": league_start(gap=200, spread=1.5, gaps=REGIONAL_GAPS),
}

# Draft features chosen on validation in stage 4 (notebook 04).
# half_life: after how many patches a game counts half; None = old games never lose weight.
DRAFT_PARAMS = {
    "champion": {"group": "champion_any", "half_life": 8, "shrink": 200},
    "counter": {"group": "counter", "half_life": None, "shrink": 200},
}

# Model chosen on validation in stage 5 (notebook 05): logistic regression on these features.
MODEL_PARAMS = {"features": ["rating", "experience", "champions", "counters"], "C": 1.0}
