"""Tables for the dashboard and the draft simulator (stage 7).

    python -m src.predict        # data/processed/lol.duckdb -> app/data/

games.parquet      every game from the validation period on. Each game is predicted by a model
                   fitted only on games before its period (validation: train; test: train +
                   validation; later games: everything up to the end of the test).
series.parquet     every series: chance before game 1 from team strength, for the whole series
teams.parquet      active teams: rating now, place in one of two rankings, latest line-up and picks
ratings.parquet    team rating game by game (for charts)
champions.parquet  champion strength now and simple statistics from the last patches
counters.parquet   score of every pair of enemy champions now
model.json         models fitted on all games, side advantage, dates

The simulator (draft_features, explain_draft) reads only these files, so the app needs no database.
"""
import json
import math
from math import comb

import numpy as np
import pandas as pd

from src.config import (CROSS_LEAGUE_EVENTS, DRAFT_PARAMS, INTERNATIONAL_LEAGUES, RATING_PARAMS, ROOT, TEST_END,
                        TEST_START, VAL_START)
from src.draft import current_scores, weights
from src.elo_variants import ROLES, EloModel, split_rankings
from src.evaluation import series_id
from src.features import FIRST_TRAIN_DAY, TEAM, build_features, counter_baseline
from src.leagues import FEEDERS, MAIN_LEAGUES
from src.models import DraftModel, sigmoid
from src.ratings import side_advantage_points

APP_DATA = ROOT / "app" / "data"
DDRAGON = ROOT / "data" / "raw" / "ddragon"
SIDES = ("blue", "red")
SLOTS = [f"{s}_{r}" for s in SIDES for r in ROLES]          # also the names of the champion columns
POINTS_TO_LOGIT = math.log(10) / 400                         # 400 rating points = 10:1 odds
PARTS = {"strona mapy": "side", "siła drużyn": "teams", "siła postaci": "champions", "kontry": "counters"}
ACTIVE_DAYS = 180       # rankings: teams with a game in the last 180 days of data
RECENT_PATCHES = 3      # champion statistics "now": the last 3 patches
GAME_COLUMNS = ["game_id", "game_date", "league", "split", "is_playoffs", "game_in_series", "patch",
                "blue_team", "red_team", *SLOTS, "blue_win"]

# Every game is predicted by a model fitted on the games before its period starts.
PERIODS = {"validation": VAL_START, "test": TEST_START,
           "after test": str((pd.Timestamp(TEST_END) + pd.Timedelta(days=1)).date())}

ACADEMIES = {"LCKC", "LAS", "LDL", "NACL", "CD", "CBLOLA", "LRN", "LRS", "IGNIS", "PCL"}
REGIONAL = set(FEEDERS["LEC"][0] + FEEDERS["LEC"][1])


def league_group(league: str) -> str:
    """The league groups of notebook 07."""
    if league in ("LCK", "LPL"):
        return "1. LCK and LPL"
    if league in ("LEC", "LCS", "LTA N"):
        return "2. LEC and LCS"
    if league in MAIN_LEAGUES:
        return "3. other main leagues"
    if league in INTERNATIONAL_LEAGUES:
        return "4. international"
    if league in REGIONAL:
        return "5. European regional"
    if league in ACADEMIES:
        return "6. academies"
    return "7. cups and other"


def champion_effects(model: DraftModel, f: pd.DataFrame) -> pd.DataFrame:
    """Points of Blue's chance that each champion moves, everything else unchanged (+ helps Blue)."""
    logit, w = model.logit(f), model.weights["champions"]
    return pd.DataFrame({slot: 100 * (sigmoid(logit) - sigmoid(logit - w * f[f"champion_{slot}"].to_numpy()))
                         for slot in SLOTS}, index=f.index)


def predict_games(games: pd.DataFrame, f: pd.DataFrame, periods=PERIODS) -> pd.DataFrame:
    """Predictions for the games of every period, each by models that have not seen that period."""
    y, dates = games["blue_win"].to_numpy(), games["game_date"].astype(str).to_numpy()
    ends = list(periods.values())[1:] + ["9999-12-31"]
    out = []
    for (name, start), end in zip(periods.items(), ends):
        target = (dates >= start) & (dates < end)
        if not target.any():
            continue
        fit = (dates >= FIRST_TRAIN_DAY) & (dates < start)
        team, draft = DraftModel(TEAM).fit(f, y, fit), DraftModel().fit(f, y, fit)
        ft = f[target]
        part = games.loc[target, GAME_COLUMNS].copy()
        part["period"], part["trained_to"], part["p_const"] = name, dates[fit].max(), y[fit].mean()
        part["p_team"], part["p_draft"] = team.predict(ft), draft.predict(ft)
        # Before the draft and without the map side: the team-strength part only (for whole series).
        w = team.weights
        part["p_team_neutral"] = sigmoid(w["rating"] * (ft["rating"] - ft["side"]) + w["experience"] * ft["experience"])
        explained = draft.explain(ft).rename(columns=PARTS)
        for p in PARTS.values():
            part[f"pp_{p}"] = explained[p]
        part = part.join(champion_effects(draft, ft).add_prefix("pp_"))
        part["series"] = series_id(games.loc[target])
        out.append(part)
    if not out:
        raise ValueError("no games in any prediction period")
    out = pd.concat(out)
    out["league_group"] = out["league"].map(league_group)
    out["league_game"] = ~out["league"].isin(CROSS_LEAGUE_EVENTS)   # a regular league, not a cup or an international event
    return out.reset_index(drop=True)


def p_best_of(p, n: int):
    """Chance of winning a best-of-n series when every map is won with chance p, independently."""
    need = (n + 1) // 2
    p = np.asarray(p, float)
    return sum(comb(need - 1 + k, k) * p ** need * (1 - p) ** k for k in range(need))


def series_table(g: pd.DataFrame) -> pd.DataFrame:
    """One row per series: team strength before game 1, turned into a chance for the whole series.

    Team A = Blue in game 1. The format comes from the score (1 win = Bo1, 2 = Bo3, 3 = Bo5); series with
    a missing first game, gaps or a score that fits no format (e.g. 1:1) are left out.
    """
    g = g.sort_values(["series", "game_in_series"])
    winner = np.where(g["blue_win"] == 1, g["blue_team"], g["red_team"])
    wins = g.assign(winner=winner).groupby(["series", "winner"]).size()
    out = g.groupby("series").head(1).set_index("series")[
        ["game_date", "league", "league_group", "league_game", "period", "blue_team", "red_team", "p_team_neutral"]
    ].rename(columns={"blue_team": "team_a", "red_team": "team_b", "p_team_neutral": "p_map"})
    out["games"] = g.groupby("series").size()
    out["first"], out["last"] = g.groupby("series")["game_in_series"].min(), g.groupby("series")["game_in_series"].max()
    out["wins_a"] = [wins.get((s, a), 0) for s, a in zip(out.index, out["team_a"])]
    out["wins_b"] = [wins.get((s, b), 0) for s, b in zip(out.index, out["team_b"])]
    top = out[["wins_a", "wins_b"]].max(axis=1)
    out["best_of"] = np.select([(top == 1) & (out["games"] == 1), (top == 2) & out["games"].between(2, 3),
                                (top == 3) & out["games"].between(3, 5)], [1, 3, 5], 0)
    whole = (out["first"] == 1) & (out["last"] - out["first"] + 1 == out["games"]) & (out["best_of"] > 0)
    out = out[whole & (out["wins_a"] != out["wins_b"])].copy()
    out["p_series"] = [float(p_best_of(p, n)) for p, n in zip(out["p_map"], out["best_of"])]
    out["a_won"] = (out["wins_a"] > out["wins_b"]).astype(int)
    return out.drop(columns=["first", "last"]).reset_index()


def _halves(games: pd.DataFrame) -> pd.DataFrame:
    """Each game as two rows, one per team: key, time, players and champions by role."""
    halves = []
    for s in SIDES:
        cols = {f"{s}_team_key": "team_key", "game_ts": "ts",
                **{f"{s}_{r}_player": f"{r}_player" for r in ROLES}, **{f"{s}_{r}": f"{r}_champion" for r in ROLES}}
        halves.append(games[list(cols)].rename(columns=cols))
    return pd.concat(halves).sort_values("ts", kind="stable")


def team_tables(elo: EloModel, run: pd.DataFrame, games: pd.DataFrame, names: dict):
    """Rankings of active teams with their latest line-up, and the rating history of those teams."""
    since = pd.Timestamp(games["game_date"].max()) - pd.Timedelta(days=ACTIVE_DAYS)
    main, other = split_rankings(elo, games, since)
    teams = pd.concat([main.assign(ranking="main leagues", rank=main.index),
                       other.assign(ranking="other leagues", rank=other.index)], ignore_index=True)
    halves = _halves(games)
    last = halves.groupby("team_key").tail(1).set_index("team_key").drop(columns="ts")
    teams = teams.join(last, on="team_key").join(halves["team_key"].value_counts().rename("games"), on="team_key")
    played = pd.concat([games[f"{s}_{r}_player"] for s in SIDES for r in ROLES]).value_counts()
    # Experience as in src.draft.player_experience: log(1 + games) summed over the five players.
    teams["experience"] = sum(np.log1p(teams[f"{r}_player"].map(played)) for r in ROLES)
    for r in ROLES:
        teams[f"{r}_name"] = teams[f"{r}_player"].map(lambda key: names.get(key, key))

    history = pd.concat([
        pd.DataFrame({"team_key": games[f"{s}_team_key"], "date": games["game_date"], "league": games["league"],
                      "rating": run[f"elo_{s}"].to_numpy()}) for s in SIDES])
    # Only the team's own league and top international events: in cups (e.g. KeSPA Cup) teams often
    # field academy players, and the line-up rating drops for a few games.
    home = history["team_key"].map(teams.set_index("team_key")["league"])
    keep = (history["league"] == home) | history["league"].isin(INTERNATIONAL_LEAGUES)
    history = history[keep & (history["date"].astype(str) >= "2025-01-01")]
    return teams, history.sort_values(["team_key", "date"]).reset_index(drop=True)


def champion_table(games: pd.DataFrame, p_rating, ddragon_ids: dict) -> tuple[pd.DataFrame, list]:
    """Champion strength now (the model's feature), blind / counter split, and the last patches' statistics."""
    cfg = DRAFT_PARAMS["champion"]
    kernel = weights(games["patch_order"].nunique(), cfg["half_life"])
    table = current_scores(games, p_rating, cfg["group"], kernel, cfg["shrink"]).rename(columns={"games": "games_all"})

    blind = current_scores(games, p_rating, "champion_blind", kernel, cfg["shrink"])
    blind = pd.DataFrame(blind.index.tolist(), columns=["champion", "blind"]).assign(
        score=blind["score"].to_numpy(), games=blind["games"].to_numpy()).dropna(subset=["blind"])
    blind["blind"] = blind["blind"].map({True: "blind", False: "counter"})
    blind = blind.pivot(index="champion", columns="blind", values=["score", "games"])
    blind.columns = [f"{a}_{b}" for a, b in blind.columns]

    patches = sorted(games["patch_order"].unique())[-RECENT_PATCHES:]
    recent = games[games["patch_order"].isin(patches)]
    p = pd.Series(np.asarray(p_rating), index=games.index)[recent.index]
    long = pd.concat([pd.DataFrame({"champion": recent[f"{s}_{r}"], "role": r,
                                    "win": recent["blue_win"] if s == "blue" else 1 - recent["blue_win"],
                                    "expected": p if s == "blue" else 1 - p}) for s in SIDES for r in ROLES])
    stats = long.groupby("champion").agg(picks=("win", "size"), win_rate=("win", "mean"), expected=("expected", "mean"),
                                         role=("role", lambda x: x.mode().iloc[0]))
    bans = pd.concat([recent[f"{s}_ban{i}"] for s in SIDES for i in range(1, 6)]).value_counts()
    stats = stats.join(bans.rename("bans"), how="outer").fillna({"picks": 0, "bans": 0})
    stats["presence"] = (stats["picks"] + stats["bans"]) / len(recent)

    table = table.join(blind).join(stats, how="outer").fillna({"score": 0.0, "games_all": 0, "picks": 0, "bans": 0,
                                                              "presence": 0.0})
    table.index.name = "champion"
    table = table.reset_index()
    table["ddragon_id"] = table["champion"].map(ddragon_ids)
    return table, recent["patch"].drop_duplicates().sort_values().tolist()


def counter_table(games: pd.DataFrame, expected) -> pd.DataFrame:
    """Score of every pair of enemy champions now, from the alphabetically first champion's side."""
    cfg = DRAFT_PARAMS["counter"]
    t = current_scores(games, expected, cfg["group"], weights(games["patch_order"].nunique(), cfg["half_life"]),
                       cfg["shrink"])
    keys = pd.DataFrame(t.index.tolist(), columns=["role", "a", "b"])
    return keys[["a", "b"]].assign(score=t["score"].to_numpy(), games=t["games"].to_numpy())


def _ddragon():
    files = sorted(DDRAGON.glob("champion_*.json"))
    if not files:
        return {}, None
    data = json.loads(files[-1].read_text(encoding="utf-8"))
    return {c["name"]: c["id"] for c in data["data"].values()}, data["version"]


def build_tables(games: pd.DataFrame, f: pd.DataFrame, names: dict | None = None) -> dict:
    """Everything the app reads, from games sorted in time and their features."""
    is_train = (games["period"] == "train").to_numpy()
    side = side_advantage_points(games.loc[is_train, "blue_win"].mean())
    elo = EloModel(side_adv=side, **RATING_PARAMS)
    run = elo.run(games)
    assert np.allclose(run["p_blue"], f["p_rating"]), "the rating must be the same as in build_features"

    ddragon_ids, version = _ddragon()
    teams, history = team_tables(elo, run, games, names or {})
    champions, recent = champion_table(games, f["p_rating"].to_numpy(), ddragon_ids)
    y, fit = games["blue_win"].to_numpy(), (games["game_ts"] >= FIRST_TRAIN_DAY).to_numpy()
    meta = {
        "data_from": str(pd.Timestamp(games["game_date"].min()).date()),
        "data_until": str(pd.Timestamp(games["game_date"].max()).date()),
        "games": int(len(games)), "trained_from": FIRST_TRAIN_DAY, "side_points": float(side),
        "recent_patches": recent, "ddragon_version": version,
        "models": {"team": DraftModel(TEAM).fit(f, y, fit).to_dict(), "draft": DraftModel().fit(f, y, fit).to_dict()},
    }
    predicted = predict_games(games, f)
    return {"games": predicted, "series": series_table(predicted), "teams": teams, "ratings": history, "champions": champions,
            "counters": counter_table(games, counter_baseline(games, f)), "meta": meta}


def save_tables(tables: dict, folder=APP_DATA):
    folder.mkdir(parents=True, exist_ok=True)
    for name, table in tables.items():
        if name == "meta":
            (folder / "model.json").write_text(json.dumps(table, indent=2, ensure_ascii=False), encoding="utf-8")
        else:
            table.to_parquet(folder / f"{name}.parquet", index=False)


# ---- the simulator: works on the saved tables only ----

def simulator_state(tables: dict) -> dict:
    counters = tables["counters"]
    return {
        "meta": tables["meta"],
        "teams": tables["teams"].set_index("team_key"),
        "champion_score": tables["champions"].set_index("champion")["score"].to_dict(),
        "counter_score": dict(zip(zip(counters["a"], counters["b"]), counters["score"])),
        "models": {k: DraftModel.from_dict(v) for k, v in tables["meta"]["models"].items()},
    }


def load_state(folder=APP_DATA) -> dict:
    tables = {name: pd.read_parquet(folder / f"{name}.parquet") for name in ("teams", "champions", "counters")}
    tables["meta"] = json.loads((folder / "model.json").read_text(encoding="utf-8"))
    return simulator_state(tables)


def _pair(state, x, y):
    """Score of champion x against enemy champion y, from x's side."""
    pairs = state["counter_score"]
    return pairs.get((x, y), 0.0) if x <= y else -pairs.get((y, x), 0.0)


def draft_features(state: dict, blue_team: str, red_team: str, blue: list, red: list) -> pd.DataFrame:
    """Features of a new game: two teams with their latest line-ups, champions in the order top, jng, mid, bot, sup."""
    b, r, side = state["teams"].loc[blue_team], state["teams"].loc[red_team], state["meta"]["side_points"]
    score = state["champion_score"]
    row = {"rating": POINTS_TO_LOGIT * (b["rating"] + side - r["rating"]), "side": POINTS_TO_LOGIT * side,
           "experience": b["experience"] - r["experience"]}
    row |= {f"champion_blue_{role}": score.get(c, 0.0) for role, c in zip(ROLES, blue)}
    row |= {f"champion_red_{role}": -score.get(c, 0.0) for role, c in zip(ROLES, red)}
    row["champions"] = sum(row[f"champion_{slot}"] for slot in SLOTS)
    row["counters"] = sum(_pair(state, x, y) for x in blue for y in red)
    return pd.DataFrame([row])


def explain_draft(state: dict, f: pd.DataFrame, blue: list, red: list) -> dict:
    """Blue's chance without and with the draft, the parts of it, and the effect of each champion and pair."""
    team, draft = state["models"]["team"], state["models"]["draft"]
    logit, w = draft.logit(f)[0], draft.weights["counters"]
    pairs = pd.DataFrame([(x, y, _pair(state, x, y)) for x in blue for y in red], columns=["blue", "red", "score"])
    pairs["pp"] = 100 * (sigmoid(logit) - sigmoid(logit - w * pairs["score"]))
    return {"p_team": float(team.predict(f)[0]), "p_draft": float(draft.predict(f)[0]),
            "parts": draft.explain(f).rename(columns=PARTS).iloc[0][list(PARTS.values())],
            "champions": champion_effects(draft, f).iloc[0], "pairs": pairs}


def player_names(db_path) -> dict:
    import duckdb
    con = duckdb.connect(str(db_path), read_only=True)
    rows = con.sql("""
        SELECT p.player_key, arg_max(p.player_name, g.game_ts)
        FROM staging.stg_player_games p JOIN staging.stg_games g USING (game_id)
        WHERE p.player_key IS NOT NULL
        GROUP BY 1
    """).fetchall()
    con.close()
    return dict(rows)


def main():
    from src.config import DB_PATH
    from src.data import load_games
    games = load_games()
    tables = build_tables(games, build_features(games), player_names(DB_PATH))
    save_tables(tables)
    g = tables["games"]
    print(f"saved to {APP_DATA}: {len(g)} predicted games, {len(tables['series'])} series, {len(tables['teams'])} teams, "
          f"{len(tables['champions'])} champions, {len(tables['counters'])} pairs; data until {tables['meta']['data_until']}")


if __name__ == "__main__":
    main()
