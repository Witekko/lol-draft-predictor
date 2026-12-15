"""Champion profiles and team composition (stage 4, part B).

Source: Riot's Data Dragon champion.json (classes, attack range, rough 1-10 damage ratings).
The ratings are rough and some newer champions have none, so the damage type has manual
corrections and engage is a manual list. Both are meant to be corrected by hand in
data/champions.csv, which is the file the features read.

    python -m src.champions data/raw/ddragon/champion_16.22.1.json   # writes data/champions.csv once
"""
import json
import sys

import numpy as np
import pandas as pd

from src.config import ROOT
from src.elo_variants import ROLES

CHAMPIONS_CSV = ROOT / "data" / "champions.csv"
CARRY_ROLES = ["top", "jng", "mid", "bot"]   # damage type is counted without the support

# Data Dragon's ratings get these wrong or leave them empty.
DAMAGE_FIX = {
    "Alistar": "AP", "Leona": "AP", "Rell": "AP", "Seraphine": "AP", "Gwen": "AP",
    "Corki": "mixed", "Kai'Sa": "mixed", "Ornn": "mixed", "Jax": "mixed", "Kog'Maw": "mixed",
    "Shen": "mixed", "Udyr": "mixed", "Kayle": "mixed", "Varus": "AD", "Mel": "AP",
}

# Champions that can start a fight on their own (a first proposal, to be corrected).
ENGAGE = {
    "Alistar", "Amumu", "Ambessa", "Annie", "Blitzcrank", "Briar", "Diana", "Galio", "Gnar", "Gragas",
    "Hecarim", "Jarvan IV", "Kennen", "Leona", "Lissandra", "Malphite", "Maokai", "Nautilus", "Neeko",
    "Nocturne", "Nunu & Willump", "Ornn", "Qiyana", "Rakan", "Rek'Sai", "Rell", "Sejuani", "Sion",
    "Skarner", "Thresh", "Vi", "Volibear", "Wukong", "Xin Zhao", "Yone", "Zac",
}


def _damage(champion, tags, info):
    if champion in DAMAGE_FIX:
        return DAMAGE_FIX[champion]
    if tags[0] == "Mage":
        return "AP"
    if tags[0] == "Marksman":
        return "AD"
    if info["magic"] == info["attack"]:
        return "mixed"
    return "AP" if info["magic"] > info["attack"] else "AD"


def profiles_from_ddragon(path) -> pd.DataFrame:
    """One row per champion: class, frontline, ranged, damage type and engage."""
    data = json.load(open(path, encoding="utf-8"))["data"]
    rows = []
    for c in data.values():
        tags = c["tags"]
        rows.append({
            "champion": c["name"],
            "class": tags[0],
            "class2": tags[1] if len(tags) > 1 else "",
            "frontline": "Tank" in tags,
            "ranged": c["stats"]["attackrange"] >= 300,
            "damage": _damage(c["name"], tags, c["info"]),
            "engage": c["name"] in ENGAGE,
        })
    return pd.DataFrame(rows).sort_values("champion").reset_index(drop=True)


def load_profiles(path=CHAMPIONS_CSV) -> pd.DataFrame:
    return pd.read_csv(path).set_index("champion")


def composition(games: pd.DataFrame, profiles: pd.DataFrame) -> pd.DataFrame:
    """Per game and side: how many frontliners, engagers, ranged champions and AP/AD damage dealers.

    Columns `blue_<x>` and `red_<x>`. AP and AD are counted over the four carry roles, and a
    mixed champion counts as both.
    """
    out = pd.DataFrame(index=games.index)
    for side in ("blue", "red"):
        champs = {r: games[f"{side}_{r}"] for r in ROLES}
        flag = lambda col, roles=ROLES: sum(champs[r].map(profiles[col]).astype(float) for r in roles)
        out[f"{side}_frontline"] = flag("frontline")
        out[f"{side}_engage"] = flag("engage")
        out[f"{side}_ranged"] = flag("ranged")
        dmg = {r: champs[r].map(profiles["damage"]) for r in CARRY_ROLES}
        out[f"{side}_ap"] = sum(dmg[r].isin(["AP", "mixed"]).astype(float) for r in CARRY_ROLES)
        out[f"{side}_ad"] = sum(dmg[r].isin(["AD", "mixed"]).astype(float) for r in CARRY_ROLES)
    missing = sorted(set(games[[f"{s}_{r}" for s in ("blue", "red") for r in ROLES]].stack()) - set(profiles.index))
    if missing:
        raise ValueError(f"no profile for: {missing}")
    return out


def composition_features(comp: pd.DataFrame) -> pd.DataFrame:
    """Blue minus Red: counts, and flags for a missing piece (no frontline, no engage, one damage type)."""
    f = pd.DataFrame(index=comp.index)
    for x in ("frontline", "engage", "ranged", "ap"):
        f[x] = comp[f"blue_{x}"] - comp[f"red_{x}"]
    for name, test in {
        "no_frontline": lambda s: comp[f"{s}_frontline"] == 0,
        "no_engage": lambda s: comp[f"{s}_engage"] == 0,
        "one_damage_type": lambda s: (comp[f"{s}_ap"] == 0) | (comp[f"{s}_ad"] == 0),
    }.items():
        f[name] = test("blue").astype(float) - test("red").astype(float)
    return f


if __name__ == "__main__":
    if CHAMPIONS_CSV.exists() and "--force" not in sys.argv:
        sys.exit(f"{CHAMPIONS_CSV} exists (it may have manual corrections); use --force to overwrite")
    profiles_from_ddragon(sys.argv[1]).to_csv(CHAMPIONS_CSV, index=False)
    print("written", CHAMPIONS_CSV)
