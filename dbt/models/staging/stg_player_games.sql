-- One row per player per game: who played which champion in which role.
-- player_key: same fallback as team_key (player_id missing in ~4k rows, name always present).
with src as (
    select * from {{ source('raw', 'matches') }}
    where position <> 'team'
),

name_to_id as (
    select playername, min(playerid) as playerid
    from src
    where playerid is not null
    group by playername
    having count(distinct playerid) = 1
)

select
    s.gameid        as game_id,
    s.side,
    s.position      as role,
    s.participantid as participant_id,
    s.playerid      as player_id,
    coalesce(s.playerid, n.playerid, 'name:' || s.playername) as player_key,
    s.playername    as player_name,
    s.teamid        as team_id,
    s.champion,
    s.result        as win
from src s
left join name_to_id n on s.playerid is null and n.playername = s.playername
