"""The human's own effects on one of their cards in a match, each with its gold or gray tag.

A play counts as if it were run now, and a defense call as if it were in force for the
rival's next play. Whether each effect counts is the engine's answer
(``football_effect_live``); nothing here reads the rival's call."""

from __future__ import annotations

from src.engine.football import FootballMatchState
from src.engine.football_coach_effects import coach_upgrades
from src.engine.football_coaches import FootballCoachProfile
from src.engine.football_decks import FootballPlayDefinition, FootballSchemeDefinition
from src.engine.football_effect_lines import EffectLine, coach_line, head_coach_line, perk_line
from src.engine.football_effect_live import (
    DEFENSE_COACH_KINDS,
    OFFENSE_COACH_KINDS,
    coach_counts_now,
    defense_coach_counts,
    defense_head_coach_counts,
    defense_perk_counts,
    head_coach_counts_now,
    offense_coach_counts,
    offense_head_coach_counts,
    offense_perk_counts,
    perk_counts_now,
)
from src.engine.football_enums import (
    FootballCoachUpgradeEffect,
    FootballCoachUpgradeKind,
    FootballPlayerPerkKind,
    FootballPosition,
    FootballTeamSide,
)
from src.engine.football_shop_catalog import COACH_UPGRADE_CATALOG
from src.ui.football_card_boxes import GOLD, LIT, UNLIT, BoxLine, coach_lines, perk_lines

HUMAN = FootballTeamSide.TEAM_A
CardDefinition = FootballPlayDefinition | FootballSchemeDefinition
_COACH_NAMES = {card.coach_upgrade_effect.kind: card.name for card in reversed(COACH_UPGRADE_CATALOG)}


def lit_perks(match: FootballMatchState, definition: CardDefinition) -> frozenset[FootballPlayerPerkKind]:
    """The perks of the card's leader that count."""
    counts = offense_perk_counts if isinstance(definition, FootballPlayDefinition) else defense_perk_counts
    return frozenset(kind for kind in match.team_a.players[definition.lead].perks
                     if counts(match, HUMAN, kind, definition.action))


def head_coach_lit(match: FootballMatchState, definition: CardDefinition) -> bool:
    """Whether the human's head coach for the card's side counts."""
    if isinstance(definition, FootballPlayDefinition):
        return offense_head_coach_counts(match, HUMAN, definition.action)
    return defense_head_coach_counts(match, HUMAN, definition.action)


def staff_lines(match: FootballMatchState, definition: CardDefinition) -> tuple[BoxLine, ...]:
    """The human's assistant coaches that can help this kind of card: names and lines."""
    offense = isinstance(definition, FootballPlayDefinition)
    counts = offense_coach_counts if offense else defense_coach_counts
    others = (DEFENSE_COACH_KINDS if offense else OFFENSE_COACH_KINDS) | {FootballCoachUpgradeKind.SPECIAL_TEAMS}
    lines: list[BoxLine] = []
    for effect in coach_upgrades(match, HUMAN):
        if effect.kind not in others:
            lit = counts(match, HUMAN, effect, definition.action)
            lines += [(_COACH_NAMES[effect.kind].upper(), GOLD), (coach_line(effect), LIT if lit else UNLIT)]
    return tuple(lines)


def live_facts(match: FootballMatchState, definition: CardDefinition) -> dict:
    """What ``card_boxes`` says of the human's leader and coaches for a card in a match."""
    lead = match.team_a.players[definition.lead]
    return {
        "lead": lead,
        "perks": perk_lines(lead, lit_perks(match, definition)),
        "coach": coach_lines(definition, match.team_a, head_coach_lit(match, definition)),
        "staff": staff_lines(match, definition),
    }


# -- with no card in mind: the Depth Chart and the perk chips -----------------------------------


def perk_line_now(
    match: FootballMatchState | None, position: FootballPosition, kind: FootballPlayerPerkKind,
) -> tuple[EffectLine, bool]:
    """One of the human's perks and whether its tag is gold (always, outside a match)."""
    return perk_line(kind), match is None or perk_counts_now(match, HUMAN, position, kind)


def head_coach_line_now(match: FootballMatchState | None, coach: FootballCoachProfile) -> tuple[EffectLine, bool]:
    """The same for the human's head coach."""
    return head_coach_line(coach), match is None or head_coach_counts_now(match, HUMAN, coach)


def coach_lit_now(match: FootballMatchState | None, effect: FootballCoachUpgradeEffect) -> bool:
    """Whether the tag of one of the human's assistant coaches is gold."""
    return match is None or coach_counts_now(match, HUMAN, effect)
