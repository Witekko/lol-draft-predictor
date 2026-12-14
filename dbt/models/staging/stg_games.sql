-- One row per game: when, where, which patch, and whether Blue won.
with team_rows as (
    select * from {{ source('raw', 'matches') }}
    where position = 'team'
)

select
    gameid                                        as game_id,
    cast(date as timestamp)                       as game_ts,
    cast(date as date)                            as game_date,
    league,
    year                                          as season,        -- season, NOT calendar year
    split,
    cast(playoffs as boolean)                     as is_playoffs,
    game                                          as game_in_series,
    patch,
    cast(split_part(patch, '.', 1) as integer)    as patch_major,
    cast(split_part(patch, '.', 2) as integer)    as patch_minor,
    cast(split_part(patch, '.', 1) as integer) * 100
      + cast(split_part(patch, '.', 2) as integer) as patch_order,  -- 16.20 -> 1620, sortable
    datacompleteness                              as data_completeness,
    gamelength                                    as game_length_s,
    max(case when side = 'Blue' then result end)  as blue_win
from team_rows
group by all
