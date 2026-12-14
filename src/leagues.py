"""League pyramid: which league is the second (or third) division of which main league."""

# Starting strength of main leagues: the user's own ranking (notebook 03b, task 4). Others start at 0.
MAIN_LEAGUES = {"LCK": 300, "LPL": 300, "LEC": 100, "LCS": 50, "LTA N": 50,
                "LCP": 0, "PCS": 0, "VCS": 0, "LJL": 0, "LCO": 0, "CBLOL": 0, "LTA S": 0, "LLA": 0}

# main league -> [second division leagues, third division leagues]
FEEDERS = {
    "LCK": [["LCKC"], ["LAS"]],
    "LPL": [["LDL"], []],
    "LEC": [["LFL", "PRM", "PRMP", "LVP SL", "LES", "LIT", "NLC", "TCL", "TSC", "EBL", "EPL", "HM", "LPLOL",
             "ROL", "ESLOL", "HLL", "GLL", "RL", "UL", "AL"], ["LFL2", "NL", "NEXO", "HC"]],
    "LCS": [["NACL"], []],
    "CBLOL": [["CD", "CBLOLA", "LRN", "LRS"], ["IGNIS"]],
    "PCS": [["PCL"], []],
}


# Points below the main league. Europe: LFL is close to LEC, the other regional leagues are far below.
_EUROPE_2, _EUROPE_3 = FEEDERS["LEC"]
REGIONAL_GAPS = {**dict.fromkeys(_EUROPE_2, 400), **dict.fromkeys(_EUROPE_3, 600),
                 "LFL": 100, "LFL2": 300, "NL": 300}

# Leagues shown in the main ranking; everything else goes to the second table.
TOP_LEAGUES = ["LCK", "LPL", "LEC", "LCS", "LCP", "CBLOL"]


def league_start(gap, spread=1.0, gaps=None):
    """Starting strength of every league: main league level, minus `gap` for each division below it.

    `gaps` overrides the distance to the main league for single leagues.
    """
    start = {league: spread * points for league, points in MAIN_LEAGUES.items()}
    for main, divisions in FEEDERS.items():
        for level, leagues in enumerate(divisions, start=1):
            start.update({league: start[main] - (gaps or {}).get(league, level * gap) for league in leagues})
    return start
