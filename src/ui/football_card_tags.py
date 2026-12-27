"""Names and situation tags of the special cards (plan steps 22D, 22E).

A special card has its family's plain name (plan step 22H), so its version's name tells it
apart: ``card_title`` joins the two where there is only one line, such as the Play Log. What
a version does is its one line (``football_effect_lines.CARD_LINES``). In a match its tag is
ON while the effect counts on this play, OFF while it doesn't, and PLAIN elsewhere. When
Behind, Grows, Stays Up, 1st Downs, and Copies add the current count ("GROWS +2").
The human only ever sees tags on their own cards: the rival's defense calls are
secret, and so is whether their effect fired (docs/rules/defense.md).
"""

from __future__ import annotations

from dataclasses import dataclass

from src.engine.football import FootballCardCopy, FootballMatchState
from src.engine.football_card_effects import (
    STAYS_UP_CAP,
    effect_reading,
    hand_play_copy,
    snap_situation,
)
from src.engine.football_decks import FootballPlayDefinition, FootballSchemeDefinition
from src.engine.football_effect_live import has_ball
from src.engine.football_enums import FootballCardEffect, FootballTeamSide
from src.ui.style import CARD_TAG_OFF, CARD_TAG_ON, CARD_TAG_PLAIN

HUMAN_SIDE = FootballTeamSide.TEAM_A
RIVAL_SIDE = FootballTeamSide.TEAM_B

TAG_TEXT = {
    FootballCardEffect.LATER_DOWNS: "3RD & 4TH DOWN",
    FootballCardEffect.TWO_MINUTE: "LAST 2:00",
    FootballCardEffect.RED_ZONE: "RED ZONE",
    FootballCardEffect.COMEBACK: "WHEN BEHIND",
    FootballCardEffect.STRONG_EARLY: "1ST 3 SNAPS",
    FootballCardEffect.THIRD_DOWN: "3RD & 4TH DOWN",
    FootballCardEffect.GROWS: "GROWS",
    FootballCardEffect.PUNISHES_REPEATS: "REPEATS",
    FootballCardEffect.STAYS_UP: "STAYS UP",
    FootballCardEffect.FIRST_DOWNS: "1ST DOWNS",
    FootballCardEffect.TIRES: "TIRES",
    FootballCardEffect.COPIES: "COPIES",
    FootballCardEffect.NEW_PLAY: "NEW PLAY",
    FootballCardEffect.SAME_LEAD: "SAME LEADER",
    FootballCardEffect.DRAWS: "DRAWS",
    FootballCardEffect.BALL_HUNTER: "BALL HUNTER",
    FootballCardEffect.SAME_CALL: "SAME DEFENSE",
    FootballCardEffect.NEW_CALL: "NEW DEFENSE",
    FootballCardEffect.GOAL_LINE: "GOAL LINE",
}
# Tags that add their count once it is above 0 ("GROWS +2").
COUNTED_TAGS = frozenset((
    FootballCardEffect.COMEBACK,
    FootballCardEffect.GROWS,
    FootballCardEffect.STAYS_UP,
    FootballCardEffect.FIRST_DOWNS,
    FootballCardEffect.COPIES,
))
ON = "on"
OFF = "off"
PLAIN = "plain"


@dataclass(frozen=True)
class CardTag:
    text: str
    state: str  # ON (gold), OFF (dim), or PLAIN (outside a match)
    effect: FootballCardEffect | None = None
    count: int = 0  # the number at the end of ``text`` ("GROWS +2")

    @property
    def name(self) -> str:
        """The tag's words without its count."""
        return TAG_TEXT[self.effect] if self.effect is not None else self.text


def tag_color(tag: CardTag):
    """Gold while the effect applies, dim while it doesn't, plain outside a match."""
    return CARD_TAG_ON if tag.state == ON else CARD_TAG_OFF if tag.state == OFF else CARD_TAG_PLAIN


def plain_tag(definition: FootballPlayDefinition | FootballSchemeDefinition | None) -> CardTag | None:
    """The tag outside a match (shop, Playbook), or None for a plain card."""
    effect = getattr(definition, "effect", None)
    return CardTag(TAG_TEXT[effect], PLAIN, effect) if effect is not None else None


def card_title(definition) -> str:
    """A card's name on one line, with its tag: "Inside Run · LAST 2:00" (a plain card
    or a bonus card is just its name)."""
    tag = plain_tag(definition)
    return definition.name if tag is None else f"{definition.name} · {tag.text}"


def _count(effect: FootballCardEffect, situation, copy_id) -> int:
    """The count a counted tag shows (0 for none); ``copy_id`` is a Grows copy's."""
    if effect is FootballCardEffect.GROWS:
        return situation.grow_counts.get(copy_id, 0)
    if effect is FootballCardEffect.STAYS_UP:
        return min(STAYS_UP_CAP, situation.snaps_since_first_down)
    if effect is FootballCardEffect.FIRST_DOWNS:
        return situation.drive_first_downs
    if effect is FootballCardEffect.COMEBACK:
        return max(0, -situation.margin)
    return 0  # Copies' is its yards (``_match_tag``)


def _match_tag(effect: FootballCardEffect, match: FootballMatchState,
               offense: FootballTeamSide, live: bool, play=None,
               copy_id: str | None = None, scheme=None) -> CardTag:
    text = TAG_TEXT[effect]
    count = 0
    if effect is FootballCardEffect.GROWS:
        # Your own runs are public, so the count shows whoever has the ball.
        count = _count(effect, snap_situation(match, offense), copy_id)
        if count:
            text = f"{text} +{count}"
    if not live:
        return CardTag(text, OFF, effect, count)
    conversion = match.conversion_team is not None
    situation = snap_situation(match, offense, is_conversion=conversion)
    reading = effect_reading(effect, situation, play, copy_id, scheme)
    if effect in COUNTED_TAGS and effect is not FootballCardEffect.GROWS and reading.active:
        count = (int(reading.yards) if effect is FootballCardEffect.COPIES
                 else _count(effect, situation, copy_id))
        text = f"{text} +{count}"
    return CardTag(text, ON if reading.active else OFF, effect, count)


def play_tag(definition: FootballPlayDefinition, match: FootballMatchState,
             copy: FootballCardCopy | None = None) -> CardTag | None:
    """The human's play card's tag in a match: live on their own snaps and tries.
    ``copy`` is the exact copy shown (a Grows count is its own); without one, the
    copy the engine would play."""
    if definition.effect is None:
        return None
    if copy is None:
        copy = hand_play_copy(match, definition.action, HUMAN_SIDE)
    live = match.current_drive_defensive_scheme is not None and has_ball(match, HUMAN_SIDE)
    return _match_tag(definition.effect, match, HUMAN_SIDE, live, definition.action,
                      copy.copy_id if copy is not None else None)


def scheme_tag(definition: FootballSchemeDefinition, match: FootballMatchState) -> CardTag | None:
    """The human's defense call's tag in a match: whether it counts on the rival's next play
    with this call in force (a card in hand: if it were called now)."""
    if definition.effect is None:
        return None
    return _match_tag(definition.effect, match, RIVAL_SIDE, has_ball(match, RIVAL_SIDE), scheme=definition.action)
