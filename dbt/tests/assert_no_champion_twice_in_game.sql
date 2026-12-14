-- Known source issues are monitored here (warn) and excluded in int_game_quality.
{{ config(severity='warn') }}
-- In pro play a champion can be picked only once per game (by one team).
select game_id, champion, count(*) as n
from {{ ref('stg_player_games') }}
group by game_id, champion
having count(*) > 1
