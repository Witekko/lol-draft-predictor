-- Known source issues are monitored here (warn) and excluded in int_game_quality.
{{ config(severity='warn') }}
-- A banned champion cannot appear in the same game.
with bans as (
    select game_id, ban
    from {{ ref('stg_team_games') }}, unnest([ban1, ban2, ban3, ban4, ban5]) as t(ban)
    where ban is not null
)
select p.game_id, p.champion
from {{ ref('stg_player_games') }} p
join bans b on b.game_id = p.game_id and b.ban = p.champion
