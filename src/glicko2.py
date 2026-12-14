"""Glicko-2 (Glickman, http://www.glicko.net/glicko/glicko2.pdf).

Every team has a rating, a deviation RD (how unsure we are) and a volatility (how erratic it is).
RD shrinks with every game and grows with every idle day, so a new or returning team moves faster.
"""
import math

import pandas as pd

SCALE = 173.7178


def _g(phi):
    return 1 / math.sqrt(1 + 3 * phi ** 2 / math.pi ** 2)


def _e(mu, mu_j, phi_j):
    return 1 / (1 + math.exp(-_g(phi_j) * (mu - mu_j)))


def rate(rating, rd, vol, results, tau=0.5):
    """Update one player after `results` = [(opponent_rating, opponent_rd, score), ...]."""
    mu, phi = (rating - 1500) / SCALE, rd / SCALE
    opp = [((r - 1500) / SCALE, d / SCALE, s) for r, d, s in results]
    v = 1 / sum(_g(pj) ** 2 * _e(mu, mj, pj) * (1 - _e(mu, mj, pj)) for mj, pj, _ in opp)
    score = sum(_g(pj) * (s - _e(mu, mj, pj)) for mj, pj, s in opp)
    delta = v * score

    # New volatility: find the root of f with the Illinois method (step 5 of the paper).
    a = math.log(vol ** 2)

    def f(x):
        ex = math.exp(x)
        return ex * (delta ** 2 - phi ** 2 - v - ex) / (2 * (phi ** 2 + v + ex) ** 2) - (x - a) / tau ** 2

    lo = a
    if delta ** 2 > phi ** 2 + v:
        hi = math.log(delta ** 2 - phi ** 2 - v)
    else:
        step = 1
        while f(a - step * tau) < 0:
            step += 1
        hi = a - step * tau
    f_lo, f_hi = f(lo), f(hi)
    while abs(hi - lo) > 1e-6:
        mid = lo + (lo - hi) * f_lo / (f_hi - f_lo)
        f_mid = f(mid)
        if f_mid * f_hi <= 0:
            lo, f_lo = hi, f_hi
        else:
            f_lo /= 2
        hi, f_hi = mid, f_mid
    new_vol = math.exp(lo / 2)

    phi_star = math.sqrt(phi ** 2 + new_vol ** 2)
    new_phi = 1 / math.sqrt(1 / phi_star ** 2 + 1 / v)
    new_mu = mu + new_phi ** 2 * score
    return new_mu * SCALE + 1500, new_phi * SCALE, new_vol


def run_glicko2(games: pd.DataFrame, side_adv=0.0, rd0=200.0, vol0=0.06, tau=0.5, period_days=7.0) -> pd.DataFrame:
    """One update per game. RD grows by one volatility step for every `period_days` without a game."""
    state, last, played, rows = {}, {}, {}, []
    cols = ["game_id", "game_ts", "blue_team_key", "red_team_key", "blue_win"]
    for g in games[cols].itertuples(index=False):
        now = []
        for t in (g.blue_team_key, g.red_team_key):
            r, rd, vol = state.get(t, (1500.0, rd0, vol0))
            idle = max((g.game_ts - last[t]).total_seconds() / 86400, 0) / period_days if t in last else 0
            rd = min(math.sqrt(rd ** 2 + idle * (vol * SCALE) ** 2), rd0)
            now.append((r, rd, vol))
        (rb, db, vb), (rr, dr, vr) = now
        # Both teams are uncertain, so both deviations pull the prediction towards 50%.
        phi = math.sqrt(db ** 2 + dr ** 2) / SCALE
        p = 1 / (1 + math.exp(-_g(phi) * (rb + side_adv - rr) / SCALE))
        rows.append((g.game_id, rb, rr, db, dr, played.get(g.blue_team_key, 0), played.get(g.red_team_key, 0), p))
        state[g.blue_team_key] = rate(rb + side_adv, db, vb, [(rr, dr, g.blue_win)], tau)
        state[g.blue_team_key] = (state[g.blue_team_key][0] - side_adv, *state[g.blue_team_key][1:])
        state[g.red_team_key] = rate(rr, dr, vr, [(rb + side_adv, db, 1 - g.blue_win)], tau)
        for t in (g.blue_team_key, g.red_team_key):
            last[t] = g.game_ts
            played[t] = played.get(t, 0) + 1
    return pd.DataFrame(rows, columns=["game_id", "elo_blue", "elo_red", "rd_blue", "rd_red",
                                       "games_blue", "games_red", "p_blue"])
