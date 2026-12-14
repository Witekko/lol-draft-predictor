"""Scoring helpers shared by the notebooks."""
import numpy as np
import pandas as pd


def losses(y, p):
    """Log-loss of every single game (the mean of this is the usual log-loss)."""
    y, p = np.asarray(y, float), np.clip(np.asarray(p, float), 1e-9, 1 - 1e-9)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def series_id(games: pd.DataFrame) -> pd.Series:
    """Same two teams on the same day = one series."""
    a, b = games["blue_team_key"], games["red_team_key"]
    return a.where(a < b, b) + "|" + b.where(a < b, a) + "|" + games["game_date"].astype(str)


def compare(y, p_new, p_old, series, n_boot=2000, seed=0):
    """Difference in log-loss (new - old, negative = new is better) with a 95% bootstrap interval.

    Whole series are resampled, because games of one series are not independent.
    """
    d = pd.Series(losses(y, p_new) - losses(y, p_old)).groupby(np.asarray(series)).agg(["sum", "size"])
    total, size = d["sum"].to_numpy(), d["size"].to_numpy()
    idx = np.random.default_rng(seed).integers(0, len(d), (n_boot, len(d)))
    boot = total[idx].sum(1) / size[idx].sum(1)
    return {"roznica": total.sum() / size.sum(), "od": np.percentile(boot, 2.5), "do": np.percentile(boot, 97.5)}
