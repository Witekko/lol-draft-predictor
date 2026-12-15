"""Altair charts of the dashboard.

Blue and red are the map sides: a bar to the right (blue) helps Blue, to the left (red) helps Red,
so the direction carries the meaning as well as the color. Colors come from a palette checked for
colour-blind readers.
"""
import altair as alt
import pandas as pd

BLUE, RED, GRAY, AXIS = "#257de0", "#ec4647", "#9c9c9c", "#c2c2c2"
SERIES = ["#257de0", "#f47230", "#00b894"]   # team slots 1-3 on the rating chart, fixed per slot
ROW = 30                                     # pixels per bar row


def contributions(df: pd.DataFrame, x_title="points of Blue's win chance") -> alt.LayerChart:
    """Horizontal bars of points of Blue's chance. df: columns `label` and `pp`, rows in display order."""
    df = df.assign(side=df["pp"].ge(0).map({True: "helps Blue", False: "helps Red"}),
                   text=df["pp"].map(lambda v: f"{v:+.1f}"))
    limit = max(3.0, float(df["pp"].abs().max()) * 1.3)
    base = alt.Chart(df).encode(
        y=alt.Y("label:N", sort=df["label"].tolist(), title=None, axis=alt.Axis(labelLimit=260, ticks=False, domain=False)),
        x=alt.X("pp:Q", title=f"← helps Red · {x_title} · helps Blue →", scale=alt.Scale(domain=[-limit, limit]),
                axis=alt.Axis(gridColor="#e7e7e7", domain=False, tickCount=5)),
        tooltip=[alt.Tooltip("label:N", title="what"), alt.Tooltip("pp:Q", title="points", format="+.1f"),
                 alt.Tooltip("side:N", title="")],
    )
    color = alt.Color("side:N", scale=alt.Scale(domain=["helps Blue", "helps Red"], range=[BLUE, RED]), legend=None)
    right = base.transform_filter("datum.pp >= 0").mark_bar(
        size=16, cornerRadiusTopRight=4, cornerRadiusBottomRight=4).encode(color=color)
    left = base.transform_filter("datum.pp < 0").mark_bar(
        size=16, cornerRadiusTopLeft=4, cornerRadiusBottomLeft=4).encode(color=color)
    text_right = base.transform_filter("datum.pp >= 0").mark_text(align="left", dx=5).encode(text="text:N")
    text_left = base.transform_filter("datum.pp < 0").mark_text(align="right", dx=-5).encode(text="text:N")
    zero = alt.Chart(pd.DataFrame({"x": [0]})).mark_rule(color=AXIS).encode(x="x:Q")
    # Streamlit fits the whole chart, axis included, into `height`: add room for the axis and its title.
    return (right + left + zero + text_right + text_left).properties(height=ROW * len(df) + 60)


def rating_lines(df: pd.DataFrame, slots: dict) -> alt.Chart:
    """Rating game by game. df: date, team, rating; slots: team label -> slot number (fixed color)."""
    teams = list(slots)
    return alt.Chart(df).mark_line(strokeWidth=2, interpolate="step-after",
                                   point=alt.OverlayMarkDef(size=60, opacity=0)).encode(
        x=alt.X("date:T", title=None, axis=alt.Axis(gridColor="#e7e7e7")),
        y=alt.Y("rating:Q", title="rating", scale=alt.Scale(zero=False), axis=alt.Axis(gridColor="#e7e7e7")),
        color=alt.Color("team:N", scale=alt.Scale(domain=teams, range=[SERIES[slots[t]] for t in teams]),
                        legend=alt.Legend(orient="top", title=None)),
        tooltip=[alt.Tooltip("team:N"), alt.Tooltip("date:T", title="date"), alt.Tooltip("league:N"),
                 alt.Tooltip("rating:Q", format=".0f")],
    ).properties(height=320)


def calibration(df: pd.DataFrame) -> alt.LayerChart:
    """Predicted chance against the actual win rate. df: predicted, actual, games (one row per bin)."""
    axis = dict(format="%", gridColor="#e7e7e7")
    diagonal = alt.Chart(pd.DataFrame({"x": [0, 1], "y": [0, 1]})).mark_line(color=GRAY, strokeWidth=1).encode(
        x="x:Q", y="y:Q")
    enc = dict(
        x=alt.X("predicted:Q", title="predicted chance of Blue", scale=alt.Scale(domain=[0, 1]), axis=alt.Axis(**axis)),
        y=alt.Y("actual:Q", title="Blue actually won", scale=alt.Scale(domain=[0, 1]), axis=alt.Axis(**axis)),
        tooltip=[alt.Tooltip("predicted:Q", format=".1%", title="predicted"),
                 alt.Tooltip("actual:Q", format=".1%", title="actual"), alt.Tooltip("games:Q")])
    line = alt.Chart(df).mark_line(color=BLUE, strokeWidth=2).encode(**enc)
    dots = alt.Chart(df).mark_circle(color=BLUE, size=90, opacity=1, stroke="white", strokeWidth=2).encode(**enc)
    return (diagonal + line + dots).properties(height=340)
