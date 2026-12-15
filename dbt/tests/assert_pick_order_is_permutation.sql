-- Known source issues are monitored here (warn): picks that do not match the champions.
{{ config(severity='warn') }}
-- In a valid game with the full pick order known, the 10 champions have the pick numbers 1..10.
with g as (
    select game_id, unnest([blue_top_pick, blue_jng_pick, blue_mid_pick, blue_bot_pick, blue_sup_pick,
                            red_top_pick, red_jng_pick, red_mid_pick, red_bot_pick, red_sup_pick]) as pick_no
    from {{ ref('fct_game_drafts') }}
    where is_valid
)
select game_id, count(distinct pick_no) as n
from g
group by game_id
having count(pick_no) = 10 and count(distinct pick_no) <> 10
