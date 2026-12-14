"""Elo with switchable improvements (stage 3, part B).

strength(team) = mean over its units (the team itself, or its 5 players) of
                 own rating + strength of the unit's home league

Options:
    league_k       A: > 0 turns on league strength, learned only from games between leagues
    league_start   A: hand-made starting strength per league, e.g. {"LCK": 200}
    k_event        A: multiplies K in top international games (MSI, EWC, Worlds, First Stand)
    new_unit       B: "fixed" = start at average, "league" = start at current mean of the home league
    new_offset     B: points added to that start (negative = newcomers are assumed weaker).
                   Only for units that appear after the first season in the data: Elo uses
                   differences only, so lowering everybody's start would change nothing.
    season_reset   C: share of the distance to the mean removed at the start of a new season
    unit           C: "team" or "player"
    k_new          D: extra K for units with few games (the idea behind Glicko-2).
                   K * (1 + k_new) in the first game, the extra part halves every 10 games.

Point-in-time, like ratings.run_elo: predict first, update after.
"""
from collections import defaultdict

import pandas as pd

from src.config import CROSS_LEAGUE_EVENTS, INTERNATIONAL_LEAGUES
from src.leagues import TOP_LEAGUES
from src.ratings import expected

BASE = 1500.0
ROLES = ["top", "jng", "mid", "bot", "sup"]
_EVENTS, _INTERNATIONAL = set(CROSS_LEAGUE_EVENTS), set(INTERNATIONAL_LEAGUES)


class EloModel:
    def __init__(self, k=32, side_adv=0.0, league_k=0.0, league_start=None, k_event=1.0,
                 new_unit="fixed", new_offset=0.0, season_reset=0.0, unit="team", k_new=0.0):
        self.k, self.side_adv, self.league_k, self.k_event = k, side_adv, league_k, k_event
        self.new_unit, self.new_offset, self.season_reset, self.unit = new_unit, new_offset, season_reset, unit
        self.k_new = k_new
        self.first_season = None
        self.own = {}                                   # unit -> rating relative to its home league
        self.home = {}                                  # unit -> home league
        self.season = {}                                # unit -> last season seen
        self.league = defaultdict(float, league_start or {})  # league -> strength
        self.members = defaultdict(set)                 # league -> units
        self.team_home = {}                             # team -> home league
        self.played = defaultdict(int)

    def _league_mean(self, league):
        members = self.members[league]
        return sum(self.own[u] for u in members) / len(members) if members else 0.0

    def _prepare(self, units, league, season):
        """Register new units, move units that changed league, apply the season reset."""
        is_event = league in _EVENTS
        if self.first_season is None:
            self.first_season = season
        # Means are taken before anyone from this game is added, so the order of units does not matter.
        for u in units:
            if u not in self.own:
                mean = self._league_mean(league) if self.new_unit == "league" else 0.0
                self.own[u] = mean + (self.new_offset if season > self.first_season else 0.0)
                self.home[u] = league
                self.members[league].add(u)
            elif not is_event and self.home[u] != league:
                old = self.home[u]
                self.own[u] += self.league[old] - self.league[league]  # total strength stays the same
                self.members[old].discard(u)
                self.members[league].add(u)
                self.home[u] = league
            if self.season_reset and season > self.season.get(u, season):
                mean = self._league_mean(self.home[u]) if self.new_unit == "league" else 0.0
                self.own[u] = mean + (1 - self.season_reset) * (self.own[u] - mean)
            self.season[u] = season

    def strength(self, units):
        return BASE + sum(self.own[u] + self.league[self.home[u]] for u in units) / len(units)

    def play(self, g, blue_units, red_units):
        """Predict the game, then learn from it. Returns a row describing the state BEFORE the game."""
        self._prepare(blue_units, g.league, g.season)
        self._prepare(red_units, g.league, g.season)
        for team in (g.blue_team_key, g.red_team_key):
            if g.league not in _EVENTS or team not in self.team_home:
                self.team_home[team] = g.league
        lb, lr = self.team_home[g.blue_team_key], self.team_home[g.red_team_key]

        sb, sr = self.strength(blue_units), self.strength(red_units)
        p = expected(sb + self.side_adv, sr)
        row = (g.game_id, sb, sr, min(self.played[u] for u in blue_units),
               min(self.played[u] for u in red_units), p, lb != lr)

        k = self.k * (self.k_event if g.league in _INTERNATIONAL else 1.0)
        for units, sign in ((blue_units, 1), (red_units, -1)):
            for u in units:
                boost = 1 + self.k_new * 0.5 ** (self.played[u] / 10)
                self.own[u] += sign * k * boost * (g.blue_win - p)
                self.played[u] += 1
        if self.league_k and lb != lr:
            self.league[lb] += self.league_k * (g.blue_win - p)
            self.league[lr] -= self.league_k * (g.blue_win - p)
        return row

    def run(self, games: pd.DataFrame) -> pd.DataFrame:
        cols = ["game_id", "league", "season", "blue_team_key", "red_team_key", "blue_win"]
        blue_p, red_p = ([f"{s}_{r}_player" for r in ROLES] for s in ("blue", "red"))
        blue = games[blue_p].values.tolist() if self.unit == "player" else games[["blue_team_key"]].values.tolist()
        red = games[red_p].values.tolist() if self.unit == "player" else games[["red_team_key"]].values.tolist()
        rows = [self.play(g, b, r) for g, b, r in zip(games[cols].itertuples(index=False), blue, red)]
        return pd.DataFrame(rows, columns=["game_id", "elo_blue", "elo_red", "games_blue", "games_red",
                                           "p_blue", "is_cross_league"])


def current_table(model: EloModel, games: pd.DataFrame) -> pd.DataFrame:
    """Team strength after the last game, using each team's most recent line-up."""
    parts = []
    for s in ("blue", "red"):
        cols = [f"{s}_team_key", f"{s}_team", "game_ts"] + [f"{s}_{r}_player" for r in ROLES]
        parts.append(games[cols].set_axis(["team_key", "team", "last_game"] + ROLES, axis=1))
    last = pd.concat(parts).sort_values("last_game", kind="stable").groupby("team_key").tail(1).copy()
    last["league"] = last["team_key"].map(model.team_home)
    units = last[ROLES].values.tolist() if model.unit == "player" else last[["team_key"]].values.tolist()
    last["rating"] = [model.strength(u) for u in units]
    return last.sort_values("rating", ascending=False)[["team_key", "team", "league", "rating", "last_game"]].reset_index(drop=True)


def split_rankings(model: EloModel, games: pd.DataFrame, active_since: str):
    """Two rankings of active teams: main leagues and all the others.

    One line-up listed under two team names (e.g. after a rebrand) is kept once, under its latest name.
    """
    line_ups = []
    for s in ("blue", "red"):
        players = games[[f"{s}_{r}_player" for r in ROLES]].apply(frozenset, axis=1)
        line_ups.append(pd.DataFrame({"team_key": games[f"{s}_team_key"], "ts": games["game_ts"], "line_up": players}))
    last = pd.concat(line_ups).sort_values("ts", kind="stable").groupby("team_key")["line_up"].last()

    table = current_table(model, games)
    table = table[table["last_game"] >= active_since].assign(line_up=lambda t: t["team_key"].map(last))
    table = table.sort_values("last_game", ascending=False).drop_duplicates("line_up").drop(columns="line_up")
    table = table.sort_values("rating", ascending=False)
    parts = []
    for part in (table[table["league"].isin(TOP_LEAGUES)], table[~table["league"].isin(TOP_LEAGUES)]):
        part = part.reset_index(drop=True)
        part.index += 1
        parts.append(part)
    return parts
