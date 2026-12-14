-- One row per game with the reason to exclude it from modelling (null = valid game).
-- Problems found by the staging tests are handled here, not hidden.
with g as (select * from {{ ref('stg_games') }}),

winners as (
    select game_id, sum(win) as wins from {{ ref('stg_team_games') }} group by game_id
),

mirror as (
    select distinct game_id from {{ ref('stg_player_games') }}
    group by game_id, champion having count(*) > 1
),

banned_picked as (
    select distinct p.game_id
    from {{ ref('stg_player_games') }} p
    join (
        select game_id, ban
        from {{ ref('stg_team_games') }}, unnest([ban1, ban2, ban3, ban4, ban5]) as t(ban)
        where ban is not null
    ) b on b.game_id = p.game_id and b.ban = p.champion
)

select
    g.game_id,
    case
        when g.league in ({{ "'" ~ var('excluded_leagues') | join("', '") ~ "'" }}) then 'excluded league (non-standard rules)'
        when w.wins <> 1                  then 'result error: not exactly one winner'
        when m.game_id is not null        then 'same champion on both teams'
        when bp.game_id is not null       then 'banned champion was picked'
        when g.patch is null              then 'missing patch'
    end as exclude_reason
from g
left join winners w        using (game_id)
left join mirror m         using (game_id)
left join banned_picked bp using (game_id)
