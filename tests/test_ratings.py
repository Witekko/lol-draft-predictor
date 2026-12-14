import pandas as pd
import pytest

from src import ratings
from src.elo_variants import ROLES, EloModel
from src.evaluation import compare
from src.leagues import REGIONAL_GAPS, league_start
from src.glicko2 import rate, run_glicko2


def make_games(rows):
    """rows: (league, season, blue, red, blue_win). Players are named after their team."""
    out = []
    for i, (league, season, blue, red, win) in enumerate(rows):
        g = {"game_id": f"g{i}", "game_ts": pd.Timestamp("2025-01-01") + pd.Timedelta(days=i), "league": league,
             "season": season, "blue_team_key": blue, "red_team_key": red, "blue_team": blue, "red_team": red,
             "blue_win": win}
        for r in ROLES:
            g[f"blue_{r}_player"], g[f"red_{r}_player"] = f"{blue}-{r}", f"{red}-{r}"
        out.append(g)
    return pd.DataFrame(out)


GAMES = make_games([
    ("LCK", 2025, "A", "B", 1), ("LEC", 2025, "C", "D", 1), ("LCK", 2025, "B", "A", 0),
    ("MSI", 2025, "A", "C", 1), ("LEC", 2025, "D", "C", 1), ("MSI", 2025, "C", "A", 0), ("LCK", 2026, "A", "B", 0),
])


def test_expected_and_update():
    assert ratings.expected(1600, 1500) == pytest.approx(0.640, abs=1e-3)
    assert ratings.update(1600, 1500, 0, 20) == pytest.approx((1587.2, 1512.8), abs=0.05)


@pytest.mark.parametrize("unit", ["team", "player"])
def test_plain_variant_equals_simple_elo(unit):
    """With every option off, and with fixed line-ups, the engine must be ordinary Elo."""
    simple = ratings.run_elo(GAMES, k=32, side_adv=21)
    variant = EloModel(k=32, side_adv=21, unit=unit).run(GAMES)
    assert variant["p_blue"].tolist() == pytest.approx(simple["p_blue"].tolist())


@pytest.mark.parametrize("options", [
    {}, {"league_k": 8}, {"k_event": 2}, {"new_unit": "league", "new_offset": -50},
    {"season_reset": 0.25}, {"k_new": 1}, {"unit": "player", "league_k": 8, "new_unit": "league", "season_reset": 0.2},
])
def test_prediction_does_not_see_the_result(options):
    """Flipping the last result must not change any prediction, including the last one."""
    flipped = GAMES.copy()
    flipped.loc[flipped.index[-1], "blue_win"] = 1 - flipped["blue_win"].iloc[-1]
    assert EloModel(**options).run(GAMES)["p_blue"].tolist() == EloModel(**options).run(flipped)["p_blue"].tolist()


def test_lower_start_for_everybody_changes_nothing():
    """Elo depends on differences only, so the common starting value does not matter."""
    a, b = ratings.run_elo(GAMES, start=1500), ratings.run_elo(GAMES, start=1300)
    assert a["p_blue"].tolist() == pytest.approx(b["p_blue"].tolist())


def test_league_strength_moves_only_between_leagues():
    m = EloModel(league_k=10)
    m.run(GAMES.iloc[:3])
    assert m.league["LCK"] == 0 and m.league["LEC"] == 0
    m = EloModel(league_k=10)
    m.run(GAMES)
    assert m.league["LCK"] > 0 and m.league["LCK"] == pytest.approx(-m.league["LEC"])


def test_transfer_keeps_total_strength():
    m = EloModel(league_k=10)
    m.run(GAMES)
    before = m.strength(["A"])
    m._prepare(["A"], "LEC", 2026)
    assert m.home["A"] == "LEC" and m.strength(["A"]) == pytest.approx(before)


def test_glicko2_matches_the_paper():
    r, rd, vol = rate(1500, 200, 0.06, [(1400, 30, 1), (1550, 100, 0), (1700, 300, 0)], tau=0.5)
    assert r == pytest.approx(1464.06, abs=0.05)
    assert rd == pytest.approx(151.52, abs=0.05)
    assert vol == pytest.approx(0.05999, abs=1e-5)


def test_glicko2_prediction_does_not_see_the_result():
    flipped = GAMES.copy()
    flipped.loc[flipped.index[-1], "blue_win"] = 1 - flipped["blue_win"].iloc[-1]
    assert run_glicko2(GAMES)["p_blue"].tolist() == run_glicko2(flipped)["p_blue"].tolist()


def test_compare_is_negative_when_new_model_is_better():
    y = [1, 0, 1, 0]
    out = compare(y, [0.9, 0.1, 0.9, 0.1], [0.5] * 4, ["a", "a", "b", "c"])
    assert out["do"] < 0 and out["od"] <= out["roznica"] <= out["do"]


def test_every_division_starts_lower_than_the_one_above():
    start = league_start(gap=200, spread=1.5)
    assert start["LCK"] == 450 and start["LCKC"] == 250 and start["LAS"] == 50
    assert start["LEC"] > start["LFL"] > start["LFL2"]


def test_regional_gaps_override_only_the_listed_leagues():
    start = league_start(gap=200, spread=1.5, gaps=REGIONAL_GAPS)
    assert start["LEC"] - start["LFL"] == 100 and start["LEC"] - start["PRM"] == 400
    assert start["LCK"] - start["LCKC"] == 200
