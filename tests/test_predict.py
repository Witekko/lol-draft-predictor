import numpy as np
import pandas as pd

from src.config import TEST_START, TRAIN_END, VAL_END, VAL_START
from src.elo_variants import ROLES
from src.features import build_features
from src.predict import build_tables, draft_features, p_best_of, predict_games, simulator_state

TEAMS = {f"t{i}": [f"p{i}{r}" for r in ROLES] for i in range(6)}   # fixed line-ups


def league_games(n=200, seed=0):
    """One league, six teams, two days between games, from December 2025 to early 2027."""
    rng = np.random.default_rng(seed)
    strength = {t: rng.normal(0, 1) for t in TEAMS}
    rows = []
    for i in range(n):
        blue, red = rng.choice(list(TEAMS), 2, replace=False)
        champs, picks = rng.permutation(20)[:10], rng.permutation(10) + 1
        bans = rng.permutation(20)[:10]
        ts = pd.Timestamp("2025-12-01") + pd.Timedelta(days=2 * i)
        row = {"game_id": f"g{i:03d}", "game_ts": ts, "game_date": ts.normalize(), "league": "LCK", "season": 2026,
               "split": "", "is_playoffs": False, "game_in_series": 1, "patch": f"16.{i // 20:02d}",
               "patch_order": 1600 + i // 20, "blue_team_key": blue, "red_team_key": red, "blue_team": blue,
               "red_team": red, "blue_win": int(rng.random() < 1 / (1 + np.exp(strength[red] - strength[blue])))}
        for j, r in enumerate(ROLES):
            row |= {f"blue_{r}": f"c{champs[j]:02d}", f"red_{r}": f"c{champs[j + 5]:02d}",
                    f"blue_{r}_player": TEAMS[blue][j], f"red_{r}_player": TEAMS[red][j],
                    f"blue_{r}_pick": picks[j], f"red_{r}_pick": picks[j + 5],
                    f"blue_ban{j + 1}": f"c{bans[j]:02d}", f"red_ban{j + 1}": f"c{bans[j + 5]:02d}"}
        rows.append(row)
    games = pd.DataFrame(rows)
    date = games["game_date"].astype(str)
    games["period"] = np.where(date <= TRAIN_END, "train", np.where(date <= VAL_END, "validation", "test"))
    return games


def new_game(games, blue_team, red_team, blue, red):
    """A game right after the last one, on the same patch, that the features have not seen."""
    g = games.iloc[[-1]].copy()
    g["game_id"], g["game_ts"], g["period"] = "new", g["game_ts"] + pd.Timedelta(hours=1), "test"
    g["blue_team_key"], g["red_team_key"] = blue_team, red_team
    for j, r in enumerate(ROLES):
        g[f"blue_{r}"], g[f"red_{r}"] = blue[j], red[j]
        g[f"blue_{r}_player"], g[f"red_{r}_player"] = TEAMS[blue_team][j], TEAMS[red_team][j]
    return pd.concat([games, g], ignore_index=True)


BLUE, RED = ["c01", "c02", "c03", "c04", "c05"], ["c06", "c07", "c08", "c09", "c10"]


def test_simulator_gives_the_same_features_as_the_pipeline():
    games = league_games()
    state = simulator_state(build_tables(games, build_features(games)))
    expected = build_features(new_game(games, "t0", "t1", BLUE, RED)).iloc[-1]
    got = draft_features(state, "t0", "t1", BLUE, RED).iloc[0]
    for col in ["rating", "side", "experience", "champions", "counters"]:
        assert np.isclose(got[col], expected[col]), col


def test_swapping_teams_flips_everything_but_the_side():
    games = league_games()
    state = simulator_state(build_tables(games, build_features(games)))
    a = draft_features(state, "t0", "t1", BLUE, RED).iloc[0]
    b = draft_features(state, "t1", "t0", RED, BLUE).iloc[0]
    assert np.isclose(a["rating"] - a["side"], -(b["rating"] - b["side"]))
    for col in ["experience", "champions", "counters"]:
        assert np.isclose(a[col], -b[col]), col


def test_a_period_is_predicted_without_its_own_results():
    games = league_games()
    changed = games.copy()
    later = (changed["game_date"].astype(str) >= TEST_START).to_numpy()
    changed.loc[later, "blue_win"] = 1 - changed.loc[later, "blue_win"]
    a, b = (predict_games(g, build_features(g)) for g in (games, changed))
    val = (a["period"] == "validation").to_numpy()
    assert (a.loc[val, "trained_to"] < VAL_START).all()
    assert np.allclose(a.loc[val, "p_draft"], b.loc[val, "p_draft"])
    assert not np.allclose(a.loc[~val, "p_draft"], b.loc[~val, "p_draft"])


def test_best_of():
    assert np.isclose(p_best_of(0.6, 1), 0.6)
    assert np.isclose(p_best_of(0.6, 3), 0.6 ** 2 * (3 - 2 * 0.6))
    assert np.isclose(p_best_of(0.5, 5), 0.5)
    assert np.isclose(p_best_of(0.3, 5), 1 - p_best_of(0.7, 5))
    assert p_best_of(0.6, 5) > p_best_of(0.6, 3) > 0.6     # longer series favour the stronger team
