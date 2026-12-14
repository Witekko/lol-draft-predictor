"""Loading the modelling table from DuckDB."""
import duckdb
import pandas as pd

from src.config import DB_PATH, INTERNATIONAL_LEAGUES, TRAIN_END, VAL_END


def load_games(db_path=DB_PATH) -> pd.DataFrame:
    """Valid games from marts.fct_game_drafts, sorted in time, with a `period` column."""
    con = duckdb.connect(str(db_path), read_only=True)
    games = con.sql(
        """
        SELECT *
        FROM marts.fct_game_drafts
        WHERE is_valid
        ORDER BY game_ts, game_id
        """
    ).df()
    con.close()
    date = games["game_date"].astype(str)
    games["period"] = "test"
    games.loc[date <= VAL_END, "period"] = "validation"
    games.loc[date <= TRAIN_END, "period"] = "train"
    games["is_international"] = games["league"].isin(INTERNATIONAL_LEAGUES)
    return games.reset_index(drop=True)
