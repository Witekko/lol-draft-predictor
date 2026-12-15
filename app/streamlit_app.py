"""LoL Draft Predictor: dashboard (stage 7).

    python -m src.predict              # after new data: builds app/data/
    streamlit run app/streamlit_app.py

The app only reads app/data/, so it needs neither the raw data nor the database.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE)]

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

import charts  # noqa: E402
from src.elo_variants import ROLES  # noqa: E402
from src.evaluation import compare, losses  # noqa: E402
from src.predict import APP_DATA, draft_features, explain_draft, load_state  # noqa: E402

st.set_page_config(page_title="LoL Draft Predictor", page_icon=":material/swords:", layout="wide")

GITHUB = "https://github.com/Witekko/lol-draft-predictor"
PARTS = {"side": "Map side", "teams": "Team strength", "champions": "Champion strength", "counters": "Counters"}
ROLE_NAMES = {"top": "Top", "jng": "Jungle", "mid": "Mid", "bot": "Bot", "sup": "Support"}
PERIODS = {"validation": "Validation: Apr – mid Sep 2026", "test": "Test: mid Sep – Nov 2026 (Worlds)",
           "after test": "After the test"}
BIG_SHIFT = 5   # points: "the draft moved the chance a lot"

if not (APP_DATA / "model.json").exists():
    st.error("No data for the app. Run `python -m src.predict` first (it needs data/processed/lol.duckdb).")
    st.stop()


@st.cache_data
def load_tables():
    return {name: pd.read_parquet(APP_DATA / f"{name}.parquet") for name in ("games", "series", "teams", "ratings", "champions")}


@st.cache_resource
def load_simulator():
    return load_state()


T, S = load_tables(), load_simulator()
META = S["meta"]
ICONS = T["champions"].set_index("champion")["ddragon_id"].dropna().to_dict()


def icon(champion):
    cid = ICONS.get(champion)
    if cid and META.get("ddragon_version"):
        return f"https://ddragon.leagueoflegends.com/cdn/{META['ddragon_version']}/img/champion/{cid}.png"
    return None


def scores(d: pd.DataFrame) -> pd.DataFrame:
    """Log-loss, Brier and accuracy of the three benchmarks on the games in d."""
    y = d["blue_win"].to_numpy()
    rows = {}
    for name, col in [("Constant (Blue side win rate)", "p_const"), ("Team strength", "p_team"),
                      ("Team strength + draft", "p_draft")]:
        p = d[col].to_numpy()
        rows[name] = {"Log-loss": losses(y, p).mean(), "Brier": ((p - y) ** 2).mean(),
                      "Accuracy": ((p > 0.5) == y).mean() if col != "p_const" else max(y.mean(), 1 - y.mean())}
    return pd.DataFrame(rows).T


@st.cache_data
def draft_gain(game_ids: tuple):
    d = T["games"].set_index("game_id").loc[list(game_ids)]
    return compare(d["blue_win"], d["p_draft"], d["p_team"], d["series"])


CLOSE = 0.60   # a close game: team strength gives the favourite at most 60%
CLOSE_BINS, CLOSE_LABELS = [0.5, 0.55, 0.6, 0.7, 1.0], ["50–55%", "55–60%", "60–70%", "70%+"]


def favourite(d: pd.DataFrame) -> pd.Series:
    """The favourite's chance from team strength alone: 50% = even teams."""
    return np.maximum(d["p_team"], 1 - d["p_team"])


def by_closeness(d: pd.DataFrame) -> pd.DataFrame:
    """Accuracy and draft gain by how close the two teams are."""
    rows = []
    bins = pd.cut(favourite(d), CLOSE_BINS, include_lowest=True, labels=CLOSE_LABELS)
    for label, part in d.groupby(bins, observed=True):
        y = part["blue_win"] == 1
        gain = draft_gain(tuple(part["game_id"]))
        rows.append({"Favourite (teams)": label, "Games": len(part),
                     "Accuracy: teams": 100 * ((part["p_team"] > 0.5) == y).mean(),
                     "Accuracy: + draft": 100 * ((part["p_draft"] > 0.5) == y).mean(),
                     "Draft gain": gain["roznica"], "95% interval": f"{gain['od']:+.4f} to {gain['do']:+.4f}"})
    return pd.DataFrame(rows)


CLOSENESS_COLUMNS = {
    "Favourite (teams)": st.column_config.TextColumn(help="the favourite's chance from team strength alone"),
    "Accuracy: teams": st.column_config.NumberColumn(format="%.1f%%"),
    "Accuracy: + draft": st.column_config.NumberColumn(format="%.1f%%"),
    "Draft gain": st.column_config.NumberColumn(format="%+.4f", help="change in log-loss; negative = the draft helps"),
}


def parts_frame(values: dict) -> pd.DataFrame:
    return pd.DataFrame({"label": [PARTS[k] for k in PARTS], "pp": [values[k] for k in PARTS]})


def champion_frame(effects: dict, blue: list, red: list) -> pd.DataFrame:
    rows = [(f"Blue {ROLE_NAMES[r]}: {c}", effects[f"blue_{r}"]) for r, c in zip(ROLES, blue)]
    rows += [(f"Red {ROLE_NAMES[r]}: {c}", effects[f"red_{r}"]) for r, c in zip(ROLES, red)]
    return pd.DataFrame(rows, columns=["label", "pp"])


def icon_row(champions: list, size=44):
    cols = st.columns(len(champions))
    for col, c in zip(cols, champions):
        url = icon(c)
        if url:
            col.image(url, width=size)
        col.caption(c)


def footer():
    st.divider()
    st.caption(
        f"Data: [Oracle's Elixir](https://oracleselixir.com/), {META['data_from']} – {META['data_until']} "
        f"({META['games']:,} games). Champion icons: Riot Data Dragon {META.get('ddragon_version') or ''}. "
        f"Code: [GitHub]({GITHUB}). LoL Draft Predictor isn't endorsed by Riot Games and doesn't reflect the views "
        "or opinions of Riot Games or anyone officially involved in producing or managing Riot Games properties. "
        "Riot Games, and all associated properties are trademarks or registered trademarks of Riot Games, Inc. "
        "Not a betting tool.")


# ---------------------------------------------------------------- pages

def page_answer():
    st.title("How much does the draft matter in pro League of Legends?")
    st.markdown(
        "**Question:** how much do champion picks add to predicting the winner of a professional game, "
        "beyond the strength of the two teams?\n\n"
        "**Answer: a little.** Team strength explains most of what can be predicted. The draft adds about "
        "1 percentage point of accuracy, i.e. 4–6% of the total gain over a constant guess. At Worlds 2026 "
        "no gain from the draft could be detected (110 games).")

    test = T["games"][T["games"]["period"] == "test"]
    s = scores(test)
    team, draft = s.loc["Team strength"], s.loc["Team strength + draft"]
    gain = draft_gain(tuple(test["game_id"]))
    c = st.columns(4)
    c[0].metric("Accuracy: teams", f"{team['Accuracy']:.1%}", help="team strength only")
    c[1].metric("Accuracy: + draft", f"{draft['Accuracy']:.1%}",
                delta=f"{100 * (draft['Accuracy'] - team['Accuracy']):+.1f} pp")
    c[2].metric("Log-loss: teams", f"{team['Log-loss']:.4f}", help="team strength only; lower is better")
    c[3].metric("Log-loss: + draft", f"{draft['Log-loss']:.4f}", delta=f"{gain['roznica']:+.4f}",
                delta_color="inverse")
    st.caption(
        f"Held-out test, 17 Sep – 15 Nov 2026, {len(test):,} games, opened once after the evaluation plan was "
        f"written. Draft gain in log-loss {gain['roznica']:+.4f}, 95% interval {gain['od']:+.4f} to "
        f"{gain['do']:+.4f} (bootstrap over series). Lower log-loss is better.")

    st.subheader("Where the draft decides the favourite: close games within a league")
    league = T["games"][T["games"]["league_game"]]
    val, test_l = league[league["period"] == "validation"], league[league["period"] == "test"]

    def close_numbers(d):
        c = d[favourite(d) <= 0.55]
        y = c["blue_win"] == 1
        flip = (c["p_team"] > 0.5) != (c["p_draft"] > 0.5)
        right = (c["p_draft"] > 0.5) == y
        return len(c), ((c["p_team"] > 0.5) == y).mean(), ((c["p_draft"] > 0.5) == y).mean(), flip.mean(), right[flip].mean()

    n_v, team_v, draft_v, flip_v, won_v = close_numbers(val)
    n_t, team_t, draft_t, flip_t, won_t = close_numbers(test_l)
    st.markdown(
        "International events are rare: most pro games are regular league games. When team strength makes the "
        f"game almost even (the favourite has at most 55%), the draft flips the favourite in **{flip_v:.0%}** of "
        f"games, and the side it points to then wins **{won_v:.1%}** on validation ({n_v:,} league games) and "
        f"{won_t:.1%} on the test ({n_t:,} games). An earlier control period (Jul 2025 – Mar 2026) gives the same "
        f"picture: 32% flipped, 55.8% won. So accuracy in these games goes from {team_v:.1%} to {draft_v:.1%}. "
        "With a favourite of 60% or more the draft almost never changes who is favoured.")
    st.dataframe(by_closeness(val), hide_index=True, width="stretch", column_config=CLOSENESS_COLUMNS)
    st.caption("Validation period (Apr – mid Sep 2026), league games only: no cups, no international events. "
               "The draft gain is the change in log-loss with a 95% interval; negative = the draft helps.")

    st.subheader("What is in the app")
    st.markdown(
        "- **Draft simulator:** pick two teams and ten champions, see Blue's chance and where it comes from.\n"
        "- **Match predictions:** every game since April 2026 with the model's prediction made before the result "
        "was known, split into map side, team strength, champions and counters.\n"
        "- **Team ranking:** player-based rating with league strength, for main and other leagues.\n"
        "- **Champions:** which champions win more than their teams' rating expects right now.\n"
        "- **Model performance:** the honest scorecard: log-loss, accuracy, calibration, by league.")

    st.subheader("How the model works")
    st.markdown(
        "A logistic regression on four numbers, each computed only from games played **before** the match:\n"
        "1. **team rating:** Elo of the five players, plus the strength of their league,\n"
        "2. **experience:** how many pro games the players have,\n"
        "3. **champion strength:** how much more often teams win with each champion than their rating predicts. "
        "Old patches fade out, rare champions are pulled towards zero,\n"
        "4. **counters:** the same for pairs of enemy champions.\n\n"
        "Things checked and **not** added, because they did not improve predictions on later data: champion "
        "duos and whole team compositions, pick order (blind vs counter pick), first pick, champion classes "
        "(frontline, engage, damage type).")
    footer()


def page_simulator():
    st.title("Draft simulator")
    st.caption(
        f"State after the last game in the data ({META['data_until']}): each team plays with its latest line-up. "
        "The team on the left is Blue.")
    teams = S["teams"].sort_values("rating", ascending=False)
    labels = {k: f"{t.team} ({t.league})" for k, t in teams.iterrows()}
    champions = sorted(T["champions"]["champion"])
    ss = st.session_state
    main = teams[teams["ranking"] == "main leagues"].index
    ss.setdefault("sim_blue", main[0])
    ss.setdefault("sim_red", main[1])

    def champ_key(side, role):
        return f"sim_{side}_{role}_{ss[f'sim_{side}']}"

    def swap():
        b, r = ss["sim_blue"], ss["sim_red"]
        blue = [ss.get(f"sim_blue_{role}_{b}") for role in ROLES]
        red = [ss.get(f"sim_red_{role}_{r}") for role in ROLES]
        ss["sim_blue"], ss["sim_red"] = r, b
        for role, c in zip(ROLES, red):
            ss[f"sim_blue_{role}_{r}"] = c
        for role, c in zip(ROLES, blue):
            ss[f"sim_red_{role}_{b}"] = c

    picked = {}
    left, mid, right = st.columns([5, 1, 5])
    for col, side in ((left, "blue"), (right, "red")):
        with col:
            st.markdown(f"#### {'Blue' if side == 'blue' else 'Red'} side")
            key = st.selectbox("Team", list(labels), format_func=labels.get, key=f"sim_{side}")
            t = teams.loc[key]
            st.caption("Line-up: " + " · ".join(t[f"{r}_name"] for r in ROLES) + f" · rating {t['rating']:.0f}")
            picked[side] = []
            for role in ROLES:
                k = champ_key(side, role)
                if k not in ss:
                    ss[k] = t[f"{role}_champion"] if t[f"{role}_champion"] in champions else champions[0]
                c_icon, c_box = st.columns([1, 6], vertical_alignment="bottom")
                c = c_box.selectbox(ROLE_NAMES[role], champions, key=k)
                url = icon(c)
                if url:
                    c_icon.image(url, width=40)
                picked[side].append(c)
    with mid:
        st.write("")
        st.write("")
        st.button("⇄", on_click=swap, help="Swap sides", width="stretch")

    if ss["sim_blue"] == ss["sim_red"]:
        st.warning("Pick two different teams.")
        return
    chosen = picked["blue"] + picked["red"]
    repeated = sorted({c for c in chosen if chosen.count(c) > 1})
    if repeated:
        st.warning("A champion can be picked only once per game: " + ", ".join(repeated))
        return

    f = draft_features(S, ss["sim_blue"], ss["sim_red"], picked["blue"], picked["red"])
    e = explain_draft(S, f, picked["blue"], picked["red"])
    blue_name, red_name = teams.loc[ss["sim_blue"], "team"], teams.loc[ss["sim_red"], "team"]
    st.divider()
    c = st.columns(3)
    c[0].metric(f"{blue_name} (Blue) win chance", f"{e['p_draft']:.1%}")
    c[1].metric("Without the draft (team strength only)", f"{e['p_team']:.1%}")
    c[2].metric("Shift from the draft", f"{100 * (e['p_draft'] - e['p_team']):+.1f} pp",
                help="Champion strength + counters. In pro games the draft moves the chance by 5 points or more "
                     "in about 1 game in 4, by 8 or more in about 1 game in 10.")
    a, b = st.columns(2)
    with a:
        st.markdown("**Where the chance comes from** (built up from 50%)")
        st.altair_chart(charts.contributions(parts_frame(e["parts"].to_dict())), width="stretch")
        pairs = e["pairs"].assign(abs=lambda d: d["pp"].abs()).sort_values("abs", ascending=False).head(5)
        st.markdown("**Strongest counters in this draft**")
        st.dataframe(pd.DataFrame({"Blue": pairs["blue"], "vs Red": pairs["red"], "points for Blue": pairs["pp"]}),
                     hide_index=True, width="stretch",
                     column_config={"points for Blue": st.column_config.NumberColumn(format="%+.2f")})
    with b:
        st.markdown("**Each champion** (points it moves, the rest unchanged)")
        st.altair_chart(charts.contributions(champion_frame(e["champions"].to_dict(), picked["blue"], picked["red"])),
                        width="stretch")
    st.caption(
        f"{red_name} (Red) chance: {1 - e['p_draft']:.1%}. Champion strength and counters come from all pro games "
        "with recent patches weighted more. The model does not know the patch you have in mind, the players' "
        "own champion pools or how the teams play the composition.")
    footer()


def page_games():
    st.title("Match predictions")
    g = T["games"]
    st.caption(
        "Every game from April 2026 on. Each prediction was made by a model trained only on games before its "
        "period (validation on games to March 2026, test on games to mid September), using only what was known "
        "after the draft and before the game.")
    c = st.columns([3, 2, 2])
    main = [lg for lg in ("LCK", "LPL", "LEC", "LCS") if lg in set(g["league"])]
    leagues = c[0].multiselect("League", sorted(g["league"].unique()), default=main,
                               help="Empty = all leagues. WLDs = Worlds.")
    team = c[1].text_input("Team name contains")
    first, last = g["game_date"].min().date(), g["game_date"].max().date()
    dates = c[2].date_input("Dates", value=(first, last), min_value=first, max_value=last)
    t = st.columns(3)
    only_league = t[0].toggle("League games only", value=True, help="no cups, no international events")
    close = t[1].toggle(f"Close games: favourite ≤ {CLOSE:.0%}", value=True,
                        help="the favourite's chance from team strength alone")
    big = t[2].toggle(f"Draft moved the chance ≥ {BIG_SHIFT} points")
    d = g
    if leagues:
        d = d[d["league"].isin(leagues)]
    if only_league:
        d = d[d["league_game"]]
    if close:
        d = d[favourite(d) <= CLOSE]
    if team:
        d = d[d["blue_team"].str.contains(team, case=False) | d["red_team"].str.contains(team, case=False)]
    if isinstance(dates, tuple) and len(dates) == 2:
        d = d[(d["game_date"].dt.date >= dates[0]) & (d["game_date"].dt.date <= dates[1])]
    shift = 100 * (d["p_draft"] - d["p_team"])
    if big:
        d, shift = d[shift.abs() >= BIG_SHIFT], shift[shift.abs() >= BIG_SHIFT]
    if d.empty:
        st.info("No games match the filters. International events and cups are not league games.")
        return
    d = d.assign(shift=shift).sort_values(["game_date", "game_id"], ascending=False)
    right = (d["p_draft"] > 0.5) == (d["blue_win"] == 1)
    st.markdown(f"**{len(d):,} games** · the model picked the winner in **{right.mean():.1%}** of them "
                f"(team strength alone: {((d['p_team'] > 0.5) == (d['blue_win'] == 1)).mean():.1%})")
    view = pd.DataFrame({
        "Date": d["game_date"], "League": d["league"], "Game": d["game_in_series"], "Blue": d["blue_team"],
        "Red": d["red_team"], "Blue: teams": 100 * d["p_team"], "Blue: + draft": 100 * d["p_draft"],
        "Shift": d["shift"], "Winner": np.where(d["blue_win"] == 1, d["blue_team"], d["red_team"]),
        "Right": np.where(right, "✓", "✗")})
    event = st.dataframe(
        view, hide_index=True, width="stretch", height=360, on_select="rerun", selection_mode="single-row",
        key="games_table",
        column_config={"Date": st.column_config.DateColumn(format="D MMM YYYY"),
                       "Blue: teams": st.column_config.NumberColumn(format="%.0f%%",
                                                                    help="Blue's chance from team strength only"),
                       "Blue: + draft": st.column_config.NumberColumn(format="%.0f%%",
                                                                      help="Blue's chance with the draft"),
                       "Shift": st.column_config.NumberColumn(format="%+.1f pp", help="what the draft changed"),
                       "Right": st.column_config.TextColumn(help="did the model (with the draft) pick the winner")})
    rows = event.selection.rows
    row = d.iloc[rows[0] if rows else 0]
    if not rows:
        st.caption("Select a row to see its breakdown. Showing the most recent game.")
    game_detail(row)
    footer()


def game_detail(row):
    blue = [row[f"blue_{r}"] for r in ROLES]
    red = [row[f"red_{r}"] for r in ROLES]
    winner = row["blue_team"] if row["blue_win"] == 1 else row["red_team"]
    st.subheader(f"{row['blue_team']} (Blue) vs {row['red_team']} (Red)")
    st.caption(f"{row['game_date']:%d %b %Y} · {row['league']} · game {row['game_in_series']} · patch {row['patch']} · "
               f"winner: **{winner}** · model: {PERIODS[row['period']].split(':')[0].lower()}, trained on games to "
               f"{row['trained_to']}")
    c = st.columns(3)
    c[0].metric("Blue chance: team strength only", f"{row['p_team']:.1%}")
    c[1].metric("Blue chance: + draft", f"{row['p_draft']:.1%}")
    c[2].metric("Winner", winner)
    series = T["series"].set_index("series")
    if row["series"] in series.index:
        sr = series.loc[row["series"]]
        st.caption(f"Before game 1 (team strength only, no draft): {sr['team_a']} had {sr['p_series']:.0%} to win the "
                   f"Bo{sr['best_of']} against {sr['team_b']}. Final score {sr['wins_a']}:{sr['wins_b']}.")
    a, b = st.columns(2)
    with a:
        st.markdown("**Blue**")
        icon_row(blue)
        st.markdown("**Where the chance comes from** (built up from 50%)")
        st.altair_chart(charts.contributions(parts_frame({k: row[f"pp_{k}"] for k in PARTS})), width="stretch")
    with b:
        st.markdown("**Red**")
        icon_row(red)
        st.markdown("**Each champion** (points it moves, the rest unchanged)")
        effects = {f"{s}_{r}": row[f"pp_{s}_{r}"] for s in ("blue", "red") for r in ROLES}
        st.altair_chart(charts.contributions(champion_frame(effects, blue, red)), width="stretch")


def page_ranking():
    st.title("Team ranking")
    st.caption(
        f"Rating after the last game in the data ({META['data_until']}), teams with a game in the last 180 days. "
        "Rating = mean Elo of the latest five players plus the strength of their league; 400 points = 10:1 odds. "
        "Lower leagues meet the top ones rarely, so compare teams across them with care.")
    teams = T["teams"]
    for tab, name in zip(st.tabs(["Main leagues", "Other leagues"]), ["main leagues", "other leagues"]):
        with tab:
            t = teams[teams["ranking"] == name]
            chosen = st.multiselect("League", sorted(t["league"].unique()), key=f"rank_{name}")
            if chosen:
                t = t[t["league"].isin(chosen)]
            st.dataframe(pd.DataFrame({
                "#": t["rank"], "Team": t["team"], "League": t["league"], "Rating": t["rating"].round(),
                "Games": t["games"], "Last game": t["last_game"],
                "Line-up": t[[f"{r}_name" for r in ROLES]].astype(str).agg(" · ".join, axis=1)}),
                hide_index=True, width="stretch", height=420,
                column_config={"Rating": st.column_config.NumberColumn(format="%d"),
                               "Last game": st.column_config.DateColumn(format="D MMM YYYY")})

    st.subheader("Rating over time")
    ordered = teams.sort_values("rating", ascending=False)
    labels = {k: f"{t} ({lg})" for k, t, lg in zip(ordered["team_key"], ordered["team"], ordered["league"])}
    main = ordered[ordered["ranking"] == "main leagues"]["team_key"].tolist()
    options = [None] + list(labels)
    slots = {}
    for i, col in enumerate(st.columns(3)):
        key = col.selectbox(f"Team {i + 1}", options, index=options.index(main[i]), key=f"hist_{i}",
                            format_func=lambda k: "—" if k is None else labels[k])
        if key and labels[key] not in slots:
            slots[labels[key]] = i
    if slots:
        h = T["ratings"].assign(team=lambda d: d["team_key"].map(labels))
        h = h[h["team"].isin(slots)]
        st.altair_chart(charts.rating_lines(h, slots), width="stretch")
        st.caption("Rating before each game since January 2025, in the team's own league and at international "
                   "events. Cups are left out, because teams often field academy players there. Jumps come from "
                   "line-up changes.")
    footer()


def page_champions():
    st.title("Champions")
    c = T["champions"]
    patches = ", ".join(META["recent_patches"])
    st.caption(
        f"**Strength** is what the model uses: how many points more often teams win with the champion than their "
        f"rating predicts, recent patches weighted more, rare champions pulled towards 0. **Picks, bans, win rate** "
        f"come from the last {len(META['recent_patches'])} patches ({patches}). **Blind / counter** split the "
        "strength by whether the champion was picked before or after the enemy in the same role. It is shown for "
        "information only: as a model feature it did not improve predictions.")
    f = st.columns([2, 3, 2])
    roles = f[0].multiselect("Main role (last patches)", ROLES, format_func=ROLE_NAMES.get)
    name = f[1].text_input("Champion")
    min_games = f[2].slider("At least this many games in total", 0, 500, 50, step=25)
    d = c[c["games_all"] >= min_games]
    if roles:
        d = d[d["role"].isin(roles)]
    if name:
        d = d[d["champion"].str.contains(name, case=False)]
    d = d.sort_values("score", ascending=False)
    st.dataframe(pd.DataFrame({
        "": d["champion"].map(icon), "Champion": d["champion"], "Role": d["role"].map(ROLE_NAMES),
        "Strength": 100 * d["score"], "Blind": 100 * d["score_blind"], "Counter": 100 * d["score_counter"],
        "Presence": 100 * d["presence"], "Picks": d["picks"], "Bans": d["bans"], "Win rate": 100 * d["win_rate"],
        "Expected": 100 * d["expected"], "Games in total": d["games_all"]}),
        hide_index=True, width="stretch", height=560,
        column_config={
            "": st.column_config.ImageColumn(width="small"),
            "Strength": st.column_config.NumberColumn(format="%+.1f", help="points above what the rating expects"),
            "Blind": st.column_config.NumberColumn(format="%+.1f", help="strength when picked first in its role"),
            "Counter": st.column_config.NumberColumn(format="%+.1f", help="strength when picked after the enemy laner"),
            "Presence": st.column_config.ProgressColumn(format="%.0f%%", min_value=0, max_value=100,
                                                        help="picked or banned, share of games"),
            "Picks": st.column_config.NumberColumn(format="%d"), "Bans": st.column_config.NumberColumn(format="%d"),
            "Win rate": st.column_config.NumberColumn(format="%.0f%%"),
            "Expected": st.column_config.NumberColumn(format="%.0f%%", help="win rate the teams' rating predicts"),
            "Games in total": st.column_config.NumberColumn(format="%d")})
    footer()


def page_performance():
    st.title("Model performance")
    g = T["games"]
    st.caption(
        "Only games the model had not seen: each period is predicted by a model trained on earlier games. "
        "Log-loss and Brier: lower is better. The draft gain is the change in log-loss after adding the draft, "
        "with a 95% interval from resampling whole series.")
    c = st.columns([2, 3, 2])
    periods = [p for p in PERIODS if p in set(g["period"])]
    period = c[0].radio("Period", periods, format_func=PERIODS.get, index=periods.index("test"))
    groups = c[1].multiselect("League groups", sorted(g["league_group"].unique()), help="Empty = all")
    only_league = c[2].toggle("League games only", help="no cups, no international events")
    d = g[g["period"] == period]
    if groups:
        d = d[d["league_group"].isin(groups)]
    if only_league:
        d = d[d["league_game"]]
    gain = draft_gain(tuple(d["game_id"]))
    a, b = st.columns(2)
    with a:
        st.markdown(f"**{len(d):,} games**")
        st.dataframe(scores(d).assign(Accuracy=lambda x: 100 * x["Accuracy"]), width="stretch",
                     column_config={"Log-loss": st.column_config.NumberColumn(format="%.4f"),
                                    "Brier": st.column_config.NumberColumn(format="%.4f"),
                                    "Accuracy": st.column_config.NumberColumn(format="%.1f%%")})
        st.metric("Draft gain (log-loss)", f"{gain['roznica']:+.4f}", help="negative = the draft helps")
        st.caption(f"95% interval {gain['od']:+.4f} to {gain['do']:+.4f}. If it contains 0, this sample cannot "
                   "tell whether the draft helps.")
        rows = []
        for name, part in d.groupby("league_group"):
            y = part["blue_win"]
            rows.append({"Group": name, "Games": len(part), "Teams": losses(y, part["p_team"]).mean(),
                         "+ draft": losses(y, part["p_draft"]).mean(),
                         "Accuracy": 100 * ((part["p_draft"] > 0.5) == (y == 1)).mean()})
        by = pd.DataFrame(rows)
        by.insert(4, "Change", by["+ draft"] - by["Teams"])
        st.markdown("**By league group** (log-loss)")
        st.dataframe(by, hide_index=True, width="stretch",
                     column_config={"Teams": st.column_config.NumberColumn(format="%.4f"),
                                    "+ draft": st.column_config.NumberColumn(format="%.4f"),
                                    "Change": st.column_config.NumberColumn(format="%+.4f"),
                                    "Accuracy": st.column_config.NumberColumn(format="%.1f%%",
                                                                              help="with the draft")})
        st.markdown("**By how close the teams are**")
        st.dataframe(by_closeness(d), hide_index=True, width="stretch", column_config=CLOSENESS_COLUMNS)
        sr = T["series"][T["series"]["period"] == period]
        if groups:
            sr = sr[sr["league_group"].isin(groups)]
        if only_league:
            sr = sr[sr["league_game"]]
        rows = [{"Format": f"Bo{bo}", "Series": len(part),
                 "Accuracy": 100 * ((part["p_series"] > 0.5) == (part["a_won"] == 1)).mean(),
                 "Log-loss": losses(part["a_won"], part["p_series"]).mean()} for bo, part in sr.groupby("best_of")]
        st.markdown("**Whole series, before the draft** (team strength only)")
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch",
                     column_config={"Accuracy": st.column_config.NumberColumn(format="%.1f%%"),
                                    "Log-loss": st.column_config.NumberColumn(format="%.4f")})
        st.caption("The chance per map from team strength, without the map side, turned into a chance for the "
                   "whole series (Bo3: p²(3 − 2p)). Bookmakers' pre-match odds are also set before the draft, so "
                   "this is the number to compare them with.")
    with b:
        st.markdown("**Calibration:** when the model says 70%, does Blue win 70% of the time?")
        bins = pd.cut(d["p_draft"], np.linspace(0, 1, 11))
        cal = d.groupby(bins, observed=True).agg(predicted=("p_draft", "mean"), actual=("blue_win", "mean"),
                                                 games=("blue_win", "size")).reset_index(drop=True)
        st.altair_chart(charts.calibration(cal[cal["games"] >= 10]), width="stretch")
        st.markdown("**When the draft moves the chance a lot**, does the side it favours win?")
        shift = (100 * (d["p_draft"] - d["p_team"])).to_numpy()
        blue_favoured = shift > 0
        won = np.where(blue_favoured, d["blue_win"] == 1, d["blue_win"] == 0)
        before = 100 * np.where(blue_favoured, d["p_team"], 1 - d["p_team"])
        after = 100 * np.where(blue_favoured, d["p_draft"], 1 - d["p_draft"])
        rows = []
        for lo, hi in [(0, 2), (2, 5), (5, 8), (8, 100)]:
            m = (np.abs(shift) >= lo) & (np.abs(shift) < hi)
            if m.any():
                rows.append({"Draft shift": f"{lo}–{hi} points" if hi < 100 else f"{lo}+ points",
                             "Games": int(m.sum()), "Chance: teams": before[m].mean(),
                             "Chance: + draft": after[m].mean(), "Actually won": 100 * won[m].mean()})
        pct = st.column_config.NumberColumn(format="%.1f%%")
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch",
                     column_config={"Chance: teams": pct, "Chance: + draft": pct, "Actually won": pct})
        st.caption("For the side the draft favours: its average chance from team strength alone, with the draft, "
                   "and how often it really won. If the draft's shifts are real, the last column should be close "
                   "to the middle one, not to the first.")
    footer()


pages = [
    st.Page(page_answer, title="Answer", icon=":material/lightbulb:", default=True),
    st.Page(page_simulator, title="Draft simulator", icon=":material/sports_esports:", url_path="simulator"),
    st.Page(page_games, title="Match predictions", icon=":material/list:", url_path="matches"),
    st.Page(page_ranking, title="Team ranking", icon=":material/leaderboard:", url_path="ranking"),
    st.Page(page_champions, title="Champions", icon=":material/groups:", url_path="champions"),
    st.Page(page_performance, title="Model performance", icon=":material/monitoring:", url_path="performance"),
]
st.navigation(pages).run()
