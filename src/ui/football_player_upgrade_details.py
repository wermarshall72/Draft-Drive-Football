"""Formatting for player-upgrade projections and pending effects."""

from src.engine.football_shop_models import FootballUpgradeStat
from src.ui.football_player_draft_view import _draft_percentage


def stat_value(stat: FootballUpgradeStat, value: float) -> str:
    value = round(value, 8)
    if stat is FootballUpgradeStat.POWER:
        return f"{value:g}"
    return _draft_percentage(value)


