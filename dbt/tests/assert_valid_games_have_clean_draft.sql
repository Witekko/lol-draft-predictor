-- Strict check on the modelling table: every valid game has 10 different champions,
-- no banned champion among them, and both team keys.
with g as (select * from {{ ref('fct_game_drafts') }} where is_valid),
champs as (
    select game_id, unnest([blue_top, blue_jng, blue_mid, blue_bot, blue_sup,
                            red_top, red_jng, red_mid, red_bot, red_sup]) as champion
    from g
),
bans as (
    select game_id, unnest([blue_ban1, blue_ban2, blue_ban3, blue_ban4, blue_ban5,
                            red_ban1, red_ban2, red_ban3, red_ban4, red_ban5]) as ban
    from g
)
select game_id, 'not 10 distinct champions' as problem
from champs group by game_id having count(distinct champion) <> 10
union all
select c.game_id, 'banned champion picked'
from champs c join bans b on b.game_id = c.game_id and b.ban = c.champion
union all
select game_id, 'missing team key'
from g where blue_team_key is null or red_team_key is null
