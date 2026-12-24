from src.engine.football_decks import (
    DEFENSIVE_SCHEME_CATALOG,
    OFFENSIVE_PLAY_CATALOG,
    STARTING_DEFENSIVE_ACTIONS,
    STARTING_OFFENSIVE_ACTIONS,
)
from src.engine.football_enums import OFFENSIVE_LEADS, FootballPosition
from src.engine.football_player_catalog import FootballPlayerType
from src.ui.football_card_tags import card_title

_PLAY_LABELS = {
    definition.action: card_title(definition).upper()
    for definition in OFFENSIVE_PLAY_CATALOG.values()
}
_SCHEME_LABELS = {
    definition.action: card_title(definition).upper()
    for definition in DEFENSIVE_SCHEME_CATALOG.values()
}

_POSITION_LABELS = {
    FootballPosition.QB: "QB",
    FootballPosition.RB: "RB",
    FootballPosition.WR: "WR",
    FootballPosition.O_LINE: "O-LINE",
    FootballPosition.D_LINE: "D-LINE",
    FootballPosition.LINEBACKERS: "LINEBACKERS",
    FootballPosition.CORNERBACKS: "CORNERBACKS",
    FootballPosition.SAFETIES: "SAFETIES",
}


def lead_text(position: FootballPosition) -> str:
    """Which cards of the starting decks a player leads."""
    offense = position in OFFENSIVE_LEADS
    actions, catalog = (
        (STARTING_OFFENSIVE_ACTIONS, OFFENSIVE_PLAY_CATALOG) if offense
        else (STARTING_DEFENSIVE_ACTIONS, DEFENSIVE_SCHEME_CATALOG)
    )
    plays = " and ".join(
        catalog[action.value].family.label for action in actions
        if catalog[action.value].lead is position
    )
    return f"Leads your {plays}." if offense else f"Leads your calls that stop {plays}."


def player_perk_text(player_type: FootballPlayerType) -> str:
    """The perk's name, its card line, and its full rules on three lines; for a player
    with no perk, the starting cards they lead."""
    from src.ui.football_player_perks import perk_card_line, perk_rules

    perk = player_type.perk
    if perk is None:
        return lead_text(player_type.position)
    return f"Perk: {perk.name}\n{perk_card_line(perk)}\n{perk_rules(perk)}"
