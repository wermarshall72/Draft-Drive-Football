"""Situation tags and effect sentences for the special cards (plan steps 22D, 22E).

A special card has its family's plain name (plan step 22H), so its effect is what tells
it apart. On a card the effect is a variant symbol (football_card_variants.py, built
from the ``CardTag`` here); ``card_title`` joins name and words where there is only one
line, such as the Play Log. A tag is ON while its effect applies on the current snap,
OFF while it doesn't, PLAIN outside a match. Comeback, Grows, Stays up, and Stronger
when they convert add the current count ("WHEN BEHIND +7", "GROWS +2", "STAYS UP +3",
"1ST DOWNS +1"). Tires is ON while it is your call in force.
The human only ever sees tags on their own cards: the rival's defense calls are
secret, and so is whether their effect fired (docs/rules/defense.md).
"""

from __future__ import annotations

from dataclasses import dataclass

from src.engine.football import FootballCardCopy, FootballMatchState
from src.engine.football_card_effects import (
    BALL_HUNTER_TURNOVER,
    COPIES_CAP,
    COPIES_PER_YARD,
    FIRST_DOWN_DRAWS,
    GOAL_LINE_STOP_YARDS,
    GOAL_LINE_ZONE,
    NEW_CALL_YARDS,
    NEW_PLAY_YARDS,
    SAME_CALL_YARDS,
    SAME_LEAD_YARDS,
    STAYS_UP_CAP,
    effect_reading,
    hand_play_copy,
    snap_situation,
)
from src.engine.football_decks import FootballPlayDefinition, FootballSchemeDefinition
from src.engine.football_enums import FootballCardEffect, FootballTeamSide
from src.engine.football_shop_catalog import half_text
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
    FootballCardEffect.SAME_LEAD: "SAME LEAD",
    FootballCardEffect.DRAWS: "DRAWS",
    FootballCardEffect.BALL_HUNTER: "BALL HUNTER",
    FootballCardEffect.SAME_CALL: "SAME CALL",
    FootballCardEffect.NEW_CALL: "NEW CALL",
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
# Versions whose box says what they do on this snap ("+3 yards now", or off).
YARD_TAGS = frozenset((
    FootballCardEffect.COPIES, FootballCardEffect.NEW_PLAY, FootballCardEffect.SAME_LEAD,
    FootballCardEffect.SAME_CALL, FootballCardEffect.NEW_CALL, FootballCardEffect.GOAL_LINE,
))

# One plain sentence each, for the hand tooltip and the inspect panels.
EFFECT_TEXT = {
    FootballCardEffect.LATER_DOWNS: (
        "Its lead gets +5 power on 3rd and 4th down, -5 before."
    ),
    FootballCardEffect.TWO_MINUTE: "In the last 2:00 of either half it uses half its clock time.",
    FootballCardEffect.RED_ZONE: "More big plays near the goal line, fewer elsewhere.",
    FootballCardEffect.COMEBACK: "Its lead gets +1 power for every point you trail by.",
    FootballCardEffect.STRONG_EARLY: (
        "Its lead gets +3 power on the drive's first three snaps."
    ),
    FootballCardEffect.THIRD_DOWN: "Its lead gets +3 power on 3rd and 4th down.",
    FootballCardEffect.GROWS: (
        "This copy gains +1 yard for each earlier time you ran it this game (other copies count "
        "on their own); a run of it that gains 0 yards or less resets that to 0."
    ),
    FootballCardEffect.PUNISHES_REPEATS: (
        "The rival loses 4 yards when they run the same play twice in a row."
    ),
    FootballCardEffect.STAYS_UP: (
        "Its lead gets +1 power each rival snap without a first down, up to +5."
    ),
    FootballCardEffect.FIRST_DOWNS: (
        "Its lead gets +1 power for each rival first down this drive."
    ),
    FootballCardEffect.TIRES: (
        "The rival's lead loses an extra half bar each snap."
    ),
    FootballCardEffect.COPIES: "Gains more for each copy of this play you own.",
    FootballCardEffect.NEW_PLAY: "Gains more if you haven't run it this drive.",
    FootballCardEffect.SAME_LEAD: "Gains more if this player led the last play.",
    FootballCardEffect.DRAWS: "A first down draws you a card.",
    FootballCardEffect.BALL_HUNTER: "Takeaways are more likely.",
    FootballCardEffect.SAME_CALL: "Stronger if you stopped this play last drive.",
    FootballCardEffect.NEW_CALL: "Stronger if you stopped a different play last drive.",
    FootballCardEffect.GOAL_LINE: "Stronger near your end zone.",
}
# The newer versions' exact rules, for the Collection (the older sentences say theirs).
EFFECT_RULES = {
    FootballCardEffect.COPIES: (
        f"+1 yard for every {COPIES_PER_YARD} cards you own of this play, whoever leads them, up to "
        f"+{COPIES_CAP:g}. Special versions count."
    ),
    FootballCardEffect.NEW_PLAY: (
        f"+{NEW_PLAY_YARDS:g} yards when this play has not been run this drive, whoever led it."
    ),
    FootballCardEffect.SAME_LEAD: f"+{SAME_LEAD_YARDS:g} yards when its lead also led your last play this drive.",
    FootballCardEffect.DRAWS: (
        f"Making a first down draws {FIRST_DOWN_DRAWS} more offense card. A touchdown doesn't. It adds to Spark Plug."
    ),
    FootballCardEffect.BALL_HUNTER: (
        f"+{BALL_HUNTER_TURNOVER * 100:g} percentage points, inside the limit shared with the Takeaways coach "
        "and Ball Hawk."
    ),
    FootballCardEffect.SAME_CALL: (
        f"Rival plays gain {-SAME_CALL_YARDS:g} yards less when your last defense call stopped the same play, "
        "whoever led it."
    ),
    FootballCardEffect.NEW_CALL: (
        f"Rival plays gain {half_text(-NEW_CALL_YARDS)} yards less when your last defense call stopped a different play. "
        "Nothing on your first defensive drive."
    ),
    FootballCardEffect.GOAL_LINE: (
        f"Rival plays that start inside your {GOAL_LINE_ZONE:g} gain {-GOAL_LINE_STOP_YARDS:g} yards less."
    ),
}

ON = "on"
OFF = "off"
PLAIN = "plain"


@dataclass(frozen=True)
class CardTag:
    text: str
    state: str  # ON (gold), OFF (dim), or PLAIN (outside a match)
    effect: FootballCardEffect | None = None
    count: int = 0  # the number at the end of ``text`` ("GROWS +2")
    now: str | None = None  # a yards version's worth on this snap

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


def signed_yards(yards: float) -> str:
    """"+3 yards now", "-1½ yards now", "+½ yard now"."""
    amount = abs(yards)
    return f"{'+' if yards > 0 else '-'}{half_text(amount)} yard{'' if amount in (0.5, 1) else 's'} now"


def yards_now(effect: FootballCardEffect, yards: float) -> str | None:
    """"+3 yards now", or "Rival plays -2 yards now" for a call; "Off for this play" at 0."""
    if effect not in YARD_TAGS:
        return None
    if not yards:
        return "Off right now" if effect.defensive else "Off for this play"
    text = signed_yards(yards)
    return f"Rival plays {text}" if effect.defensive else text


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
    return CardTag(text, ON if reading.active else OFF, effect, count,
                   None if conversion else yards_now(effect, reading.yards))


def play_tag(definition: FootballPlayDefinition, match: FootballMatchState,
             copy: FootballCardCopy | None = None) -> CardTag | None:
    """The human's play card's tag in a match: live on their own snaps and tries.
    ``copy`` is the exact copy shown (a Grows count is its own); without one, the
    copy the engine would play."""
    if definition.effect is None:
        return None
    if copy is None:
        copy = hand_play_copy(match, definition.action, HUMAN_SIDE)
    in_progress = match.status.value != "completed"
    live = in_progress and match.current_drive_defensive_scheme is not None and (
        match.conversion_team is HUMAN_SIDE
        if match.conversion_team is not None
        else match.possession is HUMAN_SIDE
    )
    return _match_tag(definition.effect, match, HUMAN_SIDE, live, definition.action,
                      copy.copy_id if copy is not None else None)


def scheme_tag(definition: FootballSchemeDefinition, match: FootballMatchState, *,
               in_force: bool = False) -> CardTag | None:
    """The human's defense call's tag in a match: live for the rival's next snap
    while the human defends (choosing the call included). ``in_force`` marks the
    call in force (the active slot and the field label): a Tires call is gold
    only there, on the rival's snaps (not their try)."""
    if definition.effect is None:
        return None
    in_progress = match.status.value != "completed"
    live = in_progress and (
        match.conversion_team is RIVAL_SIDE
        if match.conversion_team is not None
        else match.possession is RIVAL_SIDE
    )
    if definition.effect is FootballCardEffect.TIRES:
        live = live and in_force and match.current_drive_defensive_scheme is definition.action
    return _match_tag(definition.effect, match, RIVAL_SIDE, live, scheme=definition.action)
