-- One row per game with everything known right after the draft (and the result).
-- This is the base table for features and models. No in-game statistics here.
with players as (
    select
        game_id,
        max(case when side = 'Blue' and role = 'top' then champion end) as blue_top,
        max(case when side = 'Blue' and role = 'jng' then champion end) as blue_jng,
        max(case when side = 'Blue' and role = 'mid' then champion end) as blue_mid,
        max(case when side = 'Blue' and role = 'bot' then champion end) as blue_bot,
        max(case when side = 'Blue' and role = 'sup' then champion end) as blue_sup,
        max(case when side = 'Red'  and role = 'top' then champion end) as red_top,
        max(case when side = 'Red'  and role = 'jng' then champion end) as red_jng,
        max(case when side = 'Red'  and role = 'mid' then champion end) as red_mid,
        max(case when side = 'Red'  and role = 'bot' then champion end) as red_bot,
        max(case when side = 'Red'  and role = 'sup' then champion end) as red_sup,
        max(case when side = 'Blue' and role = 'top' then player_key end) as blue_top_player,
        max(case when side = 'Blue' and role = 'jng' then player_key end) as blue_jng_player,
        max(case when side = 'Blue' and role = 'mid' then player_key end) as blue_mid_player,
        max(case when side = 'Blue' and role = 'bot' then player_key end) as blue_bot_player,
        max(case when side = 'Blue' and role = 'sup' then player_key end) as blue_sup_player,
        max(case when side = 'Red'  and role = 'top' then player_key end) as red_top_player,
        max(case when side = 'Red'  and role = 'jng' then player_key end) as red_jng_player,
        max(case when side = 'Red'  and role = 'mid' then player_key end) as red_mid_player,
        max(case when side = 'Red'  and role = 'bot' then player_key end) as red_bot_player,
        max(case when side = 'Red'  and role = 'sup' then player_key end) as red_sup_player
    from {{ ref('stg_player_games') }}
    group by game_id
),

-- Global pick number (1-10) of every champion. pick1..pick5 are in the team's own order;
-- the team with first pick picks 1, 4, 5, 8, 9 and the other team 2, 3, 6, 7, 10.
pick_numbers as (
    select
        p.game_id, p.side, p.role,
        case
            when t.has_first_pick is null then null
            when t.has_first_pick then [1, 4, 5, 8, 9]
            else [2, 3, 6, 7, 10]
        end[case p.champion
                when t.pick1 then 1 when t.pick2 then 2 when t.pick3 then 3
                when t.pick4 then 4 when t.pick5 then 5
            end] as pick_no
    from {{ ref('stg_player_games') }} p
    join {{ ref('stg_team_games') }} t using (game_id, side)
),

picks as (
    select
        game_id,
        max(case when side = 'Blue' and role = 'top' then pick_no end) as blue_top_pick,
        max(case when side = 'Blue' and role = 'jng' then pick_no end) as blue_jng_pick,
        max(case when side = 'Blue' and role = 'mid' then pick_no end) as blue_mid_pick,
        max(case when side = 'Blue' and role = 'bot' then pick_no end) as blue_bot_pick,
        max(case when side = 'Blue' and role = 'sup' then pick_no end) as blue_sup_pick,
        max(case when side = 'Red' and role = 'top' then pick_no end) as red_top_pick,
        max(case when side = 'Red' and role = 'jng' then pick_no end) as red_jng_pick,
        max(case when side = 'Red' and role = 'mid' then pick_no end) as red_mid_pick,
        max(case when side = 'Red' and role = 'bot' then pick_no end) as red_bot_pick,
        max(case when side = 'Red' and role = 'sup' then pick_no end) as red_sup_pick
    from pick_numbers
    group by game_id
),

blue as (select * from {{ ref('stg_team_games') }} where side = 'Blue'),
red  as (select * from {{ ref('stg_team_games') }} where side = 'Red')

select
    g.game_id, g.game_ts, g.game_date, g.league, g.season, g.split, g.is_playoffs,
    g.game_in_series, g.patch, g.patch_order, g.data_completeness,
    blue.team_key  as blue_team_key,  blue.team_name as blue_team,
    red.team_key   as red_team_key,   red.team_name  as red_team,
    blue.has_first_pick as blue_first_pick,
    blue.ban1 as blue_ban1, blue.ban2 as blue_ban2, blue.ban3 as blue_ban3, blue.ban4 as blue_ban4, blue.ban5 as blue_ban5,
    red.ban1  as red_ban1,  red.ban2  as red_ban2,  red.ban3  as red_ban3,  red.ban4  as red_ban4,  red.ban5  as red_ban5,
    p.* exclude (game_id),
    pk.* exclude (game_id),
    g.blue_win,
    q.exclude_reason,
    q.exclude_reason is null as is_valid
from {{ ref('stg_games') }} g
join blue    using (game_id)
join red     using (game_id)
join players p using (game_id)
left join picks pk using (game_id)
join {{ ref('int_game_quality') }} q using (game_id)
