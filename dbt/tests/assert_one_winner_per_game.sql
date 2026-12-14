-- Known source issues are monitored here (warn) and excluded in int_game_quality.
{{ config(severity='warn') }}
-- Exactly one of the two teams won.
select game_id, sum(win) as wins
from {{ ref('stg_team_games') }}
group by game_id
having sum(win) <> 1
