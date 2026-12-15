"""One table with every feature known after the draft (stage 4)."""
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from src.config import DRAFT_PARAMS, RATING_PARAMS
from src.draft import collect, player_experience, score, weights
from src.elo_variants import ROLES, EloModel
from src.ratings import side_advantage_points

TEAM = ["rating", "experience"]        # who plays
DRAFT = ["champions", "counters"]      # what was picked
FIRST_TRAIN_DAY = "2024-04-01"         # earlier games only warm up the histories


def fit_predict(X, y, train, predict=None):
    """Logistic regression fitted on `train` rows. Returns probabilities for `predict` rows (default: all) and the model."""
    X = np.asarray(X, float)
    model = make_pipeline(StandardScaler(), LogisticRegression(C=1.0)).fit(X[train], np.asarray(y)[train])
    return model.predict_proba(X if predict is None else X[predict])[:, 1], model


def train_rows(games: pd.DataFrame) -> np.ndarray:
    """Rows that teach the weights: the train period, without the first months that only warm up histories."""
    return (games["period"] == "train").to_numpy() & (games["game_ts"] >= FIRST_TRAIN_DAY).to_numpy()


def counter_baseline(games: pd.DataFrame, f: pd.DataFrame, fit_rows=None) -> np.ndarray:
    """Blue's chance from team strength and champions alone. Counters are surprises against it."""
    rows = train_rows(games) if fit_rows is None else fit_rows
    return fit_predict(f[TEAM + ["champions"]], games["blue_win"], rows)[0]


def _history(games, p, params, per_slot=False):
    kernel = weights(games["patch_order"].nunique(), params["half_life"])
    stats = collect(games, p, params["group"], {"k": kernel})["k"]
    return stats["surprise"] / (stats["n"] + params["shrink"]) if per_slot else score(stats, params["shrink"])


def build_features(games: pd.DataFrame, fit_rows=None) -> pd.DataFrame:
    """Features for games sorted in time; positive values favour Blue.

    fit_rows: rows used to learn the weights between rating, experience and champions, which the
    counters need. Default: the train period.
    """
    is_train = (games["period"] == "train").to_numpy()
    side = side_advantage_points(games.loc[is_train, "blue_win"].mean())
    p = EloModel(side_adv=side, **RATING_PARAMS).run(games)["p_blue"].to_numpy()

    f = pd.DataFrame(index=games.index)
    f["rating"] = np.log(p / (1 - p))
    f["side"] = np.log(10) / 400 * side   # the part of `rating` that comes from playing on Blue
    f["experience"] = player_experience(games)
    per_champion = _history(games, p, DRAFT_PARAMS["champion"], per_slot=True)   # signed: + helps Blue
    f["champions"] = per_champion.sum(axis=1)
    # Counters: surprises left after team strength AND champion strength are taken into account.
    expected = counter_baseline(games, f, fit_rows)
    f["counters"] = _history(games, expected, DRAFT_PARAMS["counter"])
    f["p_rating"] = p
    for j, (s, r) in enumerate((s, r) for s in ("blue", "red") for r in ROLES):
        f[f"champion_{s}_{r}"] = per_champion[:, j]
    return f
