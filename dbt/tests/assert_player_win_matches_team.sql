-- Player result must equal their team's result in that game.
select p.game_id, p.side, p.role
from {{ ref('stg_player_games') }} p
join {{ ref('stg_team_games') }} t using (game_id, side)
where p.win <> t.win
