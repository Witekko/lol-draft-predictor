-- One row per team per game: side, result and the draft (bans and picks in draft order).
-- team_key: team_id is missing in ~1.5k rows (mostly LJL, LPLOL), but the name is always there.
-- If the name maps to exactly one known team_id, use that id; otherwise fall back to the name.
with src as (
    select * from {{ source('raw', 'matches') }}
    where position = 'team'
),

name_to_id as (
    select teamname, min(teamid) as teamid
    from src
    where teamid is not null
    group by teamname
    having count(distinct teamid) = 1
)

select
    s.gameid           as game_id,
    s.side,
    s.teamid           as team_id,
    coalesce(s.teamid, n.teamid, 'name:' || s.teamname) as team_key,
    s.teamname         as team_name,
    s.result           as win,
    cast(s.firstPick as boolean) as has_first_pick,
    s.ban1, s.ban2, s.ban3, s.ban4, s.ban5,
    s.pick1, s.pick2, s.pick3, s.pick4, s.pick5
from src s
left join name_to_id n on s.teamid is null and n.teamname = s.teamname
