"""Draft history, point-in-time (stage 4).

Every history is a sum of "surprises": result minus what the team rating expected.
A champion that wins only because strong teams pick it gets no credit.

collect() walks through the games in time order. For each game it first reads what was known
before the game and only then adds its result.

score = weighted sum of surprises / (weighted number of games + shrink)
    weight  : how fast old patches are forgotten (see `weights`)
    shrink  : how many "average" games are added, so a champion with 2 games stays close to 0
"""
from itertools import combinations, product

import numpy as np
import pandas as pd

from src.elo_variants import ROLES

GROUPS = {
    "champion": 10,       # champion in its role, all players
    "champion_any": 10,   # champion in any role
    "player_champion": 10,  # this player on this champion
    "lane": 5,            # champion vs the direct opponent in the same role
    "counter": 25,        # champion vs every enemy champion
    "synergy": 20,        # pairs of champions in one team
    "champion_blind": 10, # champion, separately when picked before / after the enemy in its role
    "team_label": 2,      # any label of a whole team, in columns blue_label / red_label (a duo, a five, a composition type)
    "label_vs": 1,        # Blue's label against Red's label; mirror matchups are skipped
}


def weights(n_patches, half_life=None, window=None):
    """Weight of a game by the age of its patch: exponential forgetting, a fixed window, or no forgetting."""
    age = np.arange(n_patches)
    if window is not None:
        return (age < window).astype(float)
    return 0.5 ** (age / half_life) if half_life else np.ones(n_patches)


def _slots(g, group):
    """(key, sign) pairs of one game; sign = +1 if the key belongs to Blue, -1 if to Red."""
    blue, red = [getattr(g, f"blue_{r}") for r in ROLES], [getattr(g, f"red_{r}") for r in ROLES]
    if group == "champion":
        return [((r, c), 1) for r, c in zip(ROLES, blue)] + [((r, c), -1) for r, c in zip(ROLES, red)]
    if group == "champion_any":
        return [(c, 1) for c in blue] + [(c, -1) for c in red]
    if group == "player_champion":
        return ([((getattr(g, f"blue_{r}_player"), c), 1) for r, c in zip(ROLES, blue)]
                + [((getattr(g, f"red_{r}_player"), c), -1) for r, c in zip(ROLES, red)])
    if group in ("lane", "counter"):
        pairs = ([(b, r, role) for b, r, role in zip(blue, red, ROLES)] if group == "lane"
                 else [(b, r, "") for b, r in product(blue, red)])
        # One key per matchup; the sign says whether Blue has the alphabetically first champion.
        return [((role, b, r), 1) if b <= r else ((role, r, b), -1) for b, r, role in pairs]
    if group == "champion_blind":
        def blind(side, enemy, r):
            own, other = getattr(g, f"{side}_{r}_pick"), getattr(g, f"{enemy}_{r}_pick")
            return None if pd.isna(own) or pd.isna(other) else bool(own < other)
        return ([((c, blind("blue", "red", r)), 1) for r, c in zip(ROLES, blue)]
                + [((c, blind("red", "blue", r)), -1) for r, c in zip(ROLES, red)])
    if group == "team_label":
        return [(g.blue_label, 1), (g.red_label, -1)]
    if group == "label_vs":
        a, b = g.blue_label, g.red_label
        return [] if a == b else [((a, b), 1) if a < b else ((b, a), -1)]
    if group == "synergy":
        return ([(tuple(sorted(p)), 1) for p in combinations(blue, 2)]
                + [(tuple(sorted(p)), -1) for p in combinations(red, 2)])
    raise ValueError(group)


def collect(games: pd.DataFrame, p_rating, group: str, kernels: dict) -> dict:
    """For each kernel (name -> weights by patch age): arrays `surprise` and `n`, games x slots.

    `surprise` is already signed for Blue: positive = good for Blue.
    """
    order = {p: i for i, p in enumerate(sorted(games["patch_order"].unique()))}
    n_patches, names = len(order), list(kernels)
    table = np.array([kernels[k] for k in names])                       # kernels x patch age
    by_patch = [table[:, np.abs(i - np.arange(n_patches))] for i in range(n_patches)]
    out = np.zeros((2, len(names), len(games), GROUPS[group]))
    history = {}                                                        # key -> [surprises, games] per patch
    surprise = games["blue_win"].to_numpy() - np.asarray(p_rating)
    patches = games["patch_order"].map(order).to_numpy()
    for i, g in enumerate(games.itertuples(index=False)):
        slots, w = _slots(g, group), by_patch[patches[i]]
        for j, (key, sign) in enumerate(slots):
            h = history.get(key)
            if h is not None:
                out[0, :, i, j] = sign * (w @ h[0])
                out[1, :, i, j] = w @ h[1]
        for key, sign in slots:                                         # learn only after reading
            h = history.setdefault(key, np.zeros((2, n_patches)))
            h[0, patches[i]] += sign * surprise[i]
            h[1, patches[i]] += 1
    return {k: {"surprise": out[0, a], "n": out[1, a]} for a, k in enumerate(names)}


def score(stats: dict, shrink: float) -> np.ndarray:
    """One number per game: Blue's advantage minus Red's, after shrinking rare keys towards 0."""
    return (stats["surprise"] / (stats["n"] + shrink)).sum(axis=1)


def experience(stats: dict) -> np.ndarray:
    """Blue's minus Red's experience: sum of log(1 + games of this player on this champion)."""
    logs = np.log1p(stats["n"])
    return logs[:, :5].sum(axis=1) - logs[:, 5:].sum(axis=1)


def player_experience(games: pd.DataFrame) -> np.ndarray:
    """Blue's minus Red's general experience: sum of log(1 + all earlier games of each player)."""
    cols = [f"{s}_{r}_player" for s in ("blue", "red") for r in ROLES]
    played, out = {}, np.zeros(len(games))
    for i, players in enumerate(games[cols].itertuples(index=False)):
        counts = np.log1p([played.get(u, 0) for u in players])
        out[i] = counts[:5].sum() - counts[5:].sum()
        for u in players:
            played[u] = played.get(u, 0) + 1
    return out


def current_scores(games: pd.DataFrame, p_rating, group: str, kernel, shrink: float) -> pd.DataFrame:
    """State after the last game in `games`: one row per key, with its score and number of games."""
    order = {p: i for i, p in enumerate(sorted(games["patch_order"].unique()))}
    surprise = games["blue_win"].to_numpy() - np.asarray(p_rating)
    last, rows = len(order) - 1, []
    for i, g in enumerate(games.itertuples(index=False)):
        w = kernel[last - order[g.patch_order]]
        rows += [(key, w * sign * surprise[i], w) for key, sign in _slots(g, group)]
    t = pd.DataFrame(rows, columns=["key", "surprise", "weight"]).groupby("key").agg(
        surprise=("surprise", "sum"), weight=("weight", "sum"), games=("weight", "size"))
    t["score"] = t["surprise"] / (t["weight"] + shrink)
    return t.sort_values("score", ascending=False)[["score", "games"]]
