"""Team strength ratings (Elo), computed game by game.

Point-in-time: for every game we first record the prediction from ratings BEFORE the game,
and only then update the ratings with its result. So a prediction never sees its own result.
"""
import math
from collections import defaultdict

import pandas as pd


def expected(r_a: float, r_b: float) -> float:
    """Probability that A beats B. 400 points of difference = 10:1 odds."""
    return 1 / (1 + 10 ** ((r_b - r_a) / 400))


def update(r_blue: float, r_red: float, blue_win: int, k: float, side_adv: float = 0.0):
    """New ratings after one game. Blue gains exactly what Red loses."""
    e = expected(r_blue + side_adv, r_red)
    delta = k * (blue_win - e)
    return r_blue + delta, r_red - delta


def side_advantage_points(blue_winrate: float) -> float:
    """Rating points that turn a 50:50 game into `blue_winrate` for Blue."""
    return 400 * math.log10(blue_winrate / (1 - blue_winrate))


def run_elo(games: pd.DataFrame, k: float = 32, side_adv: float = 0.0, start: float = 1500.0) -> pd.DataFrame:
    """Go through games in time order.

    `games` must be sorted by time and have: game_id, blue_team_key, red_team_key, blue_win.
    Returns one row per game: ratings before the game, number of earlier games of each team,
    and p_blue = predicted probability that Blue wins.
    """
    rating = defaultdict(lambda: start)
    played = defaultdict(int)
    rows = []
    for g in games[["game_id", "blue_team_key", "red_team_key", "blue_win"]].itertuples(index=False):
        rb, rr = rating[g.blue_team_key], rating[g.red_team_key]
        rows.append((g.game_id, rb, rr, played[g.blue_team_key], played[g.red_team_key],
                     expected(rb + side_adv, rr)))
        rating[g.blue_team_key], rating[g.red_team_key] = update(rb, rr, g.blue_win, k, side_adv)
        played[g.blue_team_key] += 1
        played[g.red_team_key] += 1
    return pd.DataFrame(rows, columns=["game_id", "elo_blue", "elo_red", "games_blue", "games_red", "p_blue"])


def ratings_table(games: pd.DataFrame, k: float = 32, side_adv: float = 0.0, start: float = 1500.0) -> pd.DataFrame:
    """Ratings after the last game in `games`, one row per team (with its latest name and league)."""
    rating = defaultdict(lambda: start)
    for g in games[["blue_team_key", "red_team_key", "blue_win"]].itertuples(index=False):
        rating[g.blue_team_key], rating[g.red_team_key] = update(
            rating[g.blue_team_key], rating[g.red_team_key], g.blue_win, k, side_adv
        )
    long = pd.concat([
        games[["game_date", "league", "blue_team_key", "blue_team"]].set_axis(["date", "league", "team_key", "team"], axis=1),
        games[["game_date", "league", "red_team_key", "red_team"]].set_axis(["date", "league", "team_key", "team"], axis=1),
    ]).sort_values("date")
    info = long.groupby("team_key").agg(team=("team", "last"), league=("league", "last"),
                                        games=("team", "size"), last_game=("date", "max"))
    info["rating"] = info.index.map(rating)
    return info.sort_values("rating", ascending=False).reset_index()
