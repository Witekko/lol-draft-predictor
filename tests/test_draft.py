import numpy as np
import pandas as pd
import pytest

from src.draft import GROUPS, collect, player_experience, score, weights
from src.elo_variants import ROLES


def make_games(n=40, seed=0):
    rng = np.random.default_rng(seed)
    rows = []
    for i in range(n):
        champs, players = rng.permutation(12)[:10], rng.permutation(14)[:10]
        row = {"game_id": i, "patch_order": 1401 + i // 10, "blue_win": int(rng.random() < 0.5)}
        row |= {"blue_label": f"l{rng.integers(3)}", "red_label": f"l{rng.integers(3)}"}
        picks = rng.permutation(10) + 1
        for j, r in enumerate(ROLES):
            row |= {f"blue_{r}": f"c{champs[j]:02d}", f"red_{r}": f"c{champs[j + 5]:02d}",
                    f"blue_{r}_player": f"p{players[j]}", f"red_{r}_player": f"p{players[j + 5]}",
                    f"blue_{r}_pick": picks[j], f"red_{r}_pick": picks[j + 5]}
        rows.append(row)
    return pd.DataFrame(rows)


def run(games, group, p=0.5):
    kernel = weights(games["patch_order"].nunique(), half_life=2)
    return score(collect(games, np.full(len(games), p), group, {"k": kernel})["k"], 10)


@pytest.mark.parametrize("group", GROUPS)
def test_features_do_not_see_this_or_later_results(group):
    games = make_games()
    changed = games.copy()
    changed.loc[20:, "blue_win"] = 1 - changed.loc[20:, "blue_win"]
    assert np.allclose(run(games, group)[:21], run(changed, group)[:21])
    assert not np.allclose(run(games, group)[21:], run(changed, group)[21:])


@pytest.mark.parametrize("group", GROUPS)
def test_swapping_sides_flips_the_sign(group):
    games = make_games()
    swapped = games.rename(columns=lambda c: {"blue": "red", "red": "blue"}.get(c.split("_")[0], "") + c[c.find("_"):]
                           if c.split("_")[0] in ("blue", "red") and c != "blue_win" else c)
    swapped["blue_win"] = 1 - games["blue_win"]
    assert np.allclose(run(games, group), -run(swapped, group))


def test_expected_wins_give_no_credit():
    games = make_games()
    games["blue_win"] = 1
    assert np.allclose(run(games, "champion", p=1.0), 0)


def test_weights():
    assert weights(5, half_life=2)[[0, 2, 4]].tolist() == [1, 0.5, 0.25]
    assert weights(5, window=3).tolist() == [1, 1, 1, 0, 0]


def test_experience_counts_only_earlier_games():
    games = make_games(1)
    two = pd.concat([games, games], ignore_index=True)
    assert player_experience(two).tolist() == [0, 0]


def test_blind_pick_is_a_separate_key():
    games = make_games(2)
    games.loc[:, "blue_top"], games.loc[:, "red_top"] = "x", "y"
    games.loc[0, ["blue_top_pick", "red_top_pick"]] = [1, 2]    # game 0: x picked blind
    games.loc[1, ["blue_top_pick", "red_top_pick"]] = [2, 1]    # game 1: x picked after y
    stats = collect(games, np.full(2, 0.5), "champion_blind", {"k": weights(1)})["k"]
    assert stats["n"][1, 0] == 0    # x as a counter pick has no history yet
