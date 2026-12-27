"""Names, live values, and results of player perks.

What a perk does is its one line (``football_effect_lines.perk_line``); the rest here
describes one ``FootballPerkActivation`` (a badge or a Play Log entry).
"""

from __future__ import annotations

from src.engine.football import FootballMatchState, FootballPerkActivation
from src.engine.football_enums import FootballPlayerPerkKind as K, FootballPosition, FootballTeamSide
from src.engine.football_perk_context import YARD_PERKS, perk_history
from src.engine.football_player_catalog import PLAYER_PERKS, POSITION_CODES
from src.engine.football_roster import FootballPlayer

MINUS = "−"
POSITION_SHORT = POSITION_CODES
# The main rule, said once wherever perks are explained.
LEAD_RULE = "A perk works only when that player leads."


def _n(value: float) -> str:
    return f"{value:g}"


def perk_names(player: FootballPlayer) -> str:
    """'Clutch', or 'Clutch + Home Run'; empty without a perk."""
    return " + ".join(PLAYER_PERKS[kind].name for kind in player.perks)


def perk_progress(
    match: FootballMatchState | None, side: FootballTeamSide, position: FootballPosition, kind: K,
) -> str | None:
    """What a perk that builds on something is worth now: '+2 YDS THIS GAME' (Moneybags),
    '+3 AP SO FAR' (Bounty Hunter). None for the others and outside a match."""
    if match is None:
        return None
    if kind is K.MONEYBAGS:
        values = PLAYER_PERKS[kind].values
        saved = match.team_a_saved_ap if side is FootballTeamSide.TEAM_A else match.team_b_saved_ap
        return f"+{_n(min(values['cap'], saved // values['step'] * values['yards']))} YDS THIS GAME"
    if kind is K.BOUNTY_HUNTER:
        return f"+{perk_history(match).bounty(side, position)} AP SO FAR"
    return None


def activation_result(activation: FootballPerkActivation) -> str:
    """Short upper-case effect for a badge."""
    kind, value = activation.kind, activation.value
    if kind in YARD_PERKS:
        return f"{'+' if PLAYER_PERKS[kind].offense else MINUS}{_n(value)} {'YD' if value == 1 else 'YDS'}"
    return {
        K.SPARK_PLUG: f"DREW {_n(value)}",
        K.CLOCK_KILLER: f"+{_n(value)}s CLOCK",
        K.IRON_MAN: "NEVER TIRED",
        K.HOME_RUN: "BIG PLAY",
        K.PICKPOCKET: "RIVAL DISCARDS",
        K.BOUNTY_HUNTER: f"+{_n(value)} AP",
        K.BRUISER: f"RIVAL {MINUS}{_n(value)} ENERGY",
        K.BALL_HAWK: "TAKEAWAY",
    }[kind]


def activation_log_text(activation: FootballPerkActivation) -> str:
    """A compact Play Log entry: 'Clutch (+6 yds)', 'Bounty Hunter (+3 AP)'."""
    result = activation_result(activation)
    text = result if result.endswith("AP") else result.lower()
    return f"{PLAYER_PERKS[activation.kind].name} ({text})"
