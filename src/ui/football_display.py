from src.engine.football_decks import (
    DEFENSIVE_SCHEME_CATALOG,
    OFFENSIVE_PLAY_CATALOG,
)
from src.engine.football_enums import FootballPosition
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
