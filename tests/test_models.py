import numpy as np
import pandas as pd

from src.elo_variants import ROLES
from src.models import DraftModel, sigmoid


def fake_features(n=400, seed=0):
    rng = np.random.default_rng(seed)
    f = pd.DataFrame({"rating": rng.normal(0, 1, n), "experience": rng.normal(0, 2, n),
                      "champions": rng.normal(0, 0.1, n), "counters": rng.normal(0, 0.05, n)})
    f["side"] = 0.12
    for s in ("blue", "red"):
        for r in ROLES:
            f[f"champion_{s}_{r}"] = f["champions"] / 10
    y = (rng.random(n) < sigmoid(f["rating"] + 3 * f["champions"])).astype(int)
    return f, y


def test_raw_weights_give_the_same_prediction_as_sklearn():
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    f, y = fake_features()
    cols = ["rating", "experience", "champions", "counters"]
    ref = make_pipeline(StandardScaler(), LogisticRegression()).fit(f[cols], y).predict_proba(f[cols])[:, 1]
    assert np.allclose(DraftModel(cols).fit(f, y, f.index).predict(f), ref)


def test_explanation_adds_up_to_the_prediction():
    f, y = fake_features()
    m = DraftModel().fit(f, y, f.index)
    e = m.explain(f)
    assert np.allclose(50 + e.drop(columns="szansa Blue").sum(axis=1), 100 * m.predict(f))
    assert np.allclose(e["szansa Blue"], 100 * m.predict(f))
    assert np.allclose(m.champions(f.iloc[0]).sum(), m.parts(f)["siła postaci"].iloc[0])
