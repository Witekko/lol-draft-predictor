-- Every game has exactly 12 raw rows: 10 players + 2 team rows.
select gameid, count(*) as n
from {{ source('raw', 'matches') }}
group by gameid
having count(*) <> 12
