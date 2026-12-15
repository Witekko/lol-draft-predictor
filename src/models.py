"""The chosen model (stage 5) and the explanation of a single prediction."""
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

from src.config import MODEL_PARAMS
from src.elo_variants import ROLES

FEATURES = MODEL_PARAMS["features"]


def sigmoid(x):
    return 1 / (1 + np.exp(-np.asarray(x, float)))


class DraftModel:
    """Logistic regression on standardised features, with weights translated back to the raw scale.

    logit(p_blue) = intercept + sum(weight * feature), so every feature's share of a prediction is visible.
    """

    def __init__(self, features=FEATURES, C=MODEL_PARAMS["C"]):
        self.features, self.C = list(features), C

    def fit(self, f: pd.DataFrame, y, rows):
        X = f.loc[rows, self.features].to_numpy(float)
        self.mean_, self.std_ = X.mean(axis=0), X.std(axis=0)
        lr = LogisticRegression(C=self.C).fit((X - self.mean_) / self.std_, np.asarray(y)[rows])
        self.weights = pd.Series(lr.coef_[0] / self.std_, index=self.features)
        self.intercept = lr.intercept_[0] - (self.weights * self.mean_).sum()
        return self

    def to_dict(self) -> dict:
        return {"features": self.features, "C": self.C, "weights": self.weights.to_dict(),
                "intercept": float(self.intercept)}

    @classmethod
    def from_dict(cls, d: dict) -> "DraftModel":
        model = cls(d["features"], d["C"])
        model.weights, model.intercept = pd.Series(d["weights"])[model.features], d["intercept"]
        return model

    def logit(self, f: pd.DataFrame):
        return self.intercept + f[self.features].to_numpy(float) @ self.weights.to_numpy()

    def predict(self, f: pd.DataFrame):
        return sigmoid(self.logit(f))

    def parts(self, f: pd.DataFrame) -> pd.DataFrame:
        """Logit split into groups. The model's own Blue bias goes into "strona mapy"."""
        w = self.weights.reindex(["rating", "experience", "champions", "counters"], fill_value=0.0)
        out = pd.DataFrame(index=f.index)
        out["strona mapy"] = self.intercept + w["rating"] * f["side"]
        out["siła drużyn"] = w["rating"] * (f["rating"] - f["side"]) + w["experience"] * f["experience"]
        out["siła postaci"] = w["champions"] * f["champions"]
        out["kontry"] = w["counters"] * f["counters"]
        return out

    def explain(self, f: pd.DataFrame) -> pd.DataFrame:
        """Blue's chance built up step by step from 50%, in percentage points.

        Groups are added in a fixed order (side, teams, champions, counters); in another order the
        points would differ a little, because the scale is not linear.
        """
        parts, total, before = self.parts(f), 0.0, sigmoid(0.0)
        out = pd.DataFrame(index=f.index)
        for name in parts:
            total = total + parts[name]
            now = sigmoid(total)
            out[name] = 100 * (now - before)
            before = now
        out["szansa Blue"] = 100 * before
        return out

    def champions(self, f_row: pd.Series) -> pd.Series:
        """Share of each of the 10 champions in the champion part, in logit units (+ helps Blue)."""
        w = self.weights.get("champions", 0.0)
        return pd.Series({f"{s} {r}": w * f_row[f"champion_{s}_{r}"] for s in ("blue", "red") for r in ROLES})
