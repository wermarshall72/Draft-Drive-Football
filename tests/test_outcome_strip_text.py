"""The box under the field at the longest real names: the play's name, its perk badges, the
prompt or replay label, and the decision buttons are always whole, and the detail is whole
or gives up whole parts, never "..." (plan steps 21 and 22M)."""

from __future__ import annotations

from dataclasses import replace

import pygame
import pytest

from src.engine.football import (
    FootballMatchEvent,
    FootballPerkActivation,
    FootballPlayResult,
)
from src.engine.football_decks import OFFENSIVE_PLAY_CATALOG
from src.engine.football_enums import (
    FootballMatchStatus,
    FootballTeamSide,
    FootballTurnoverType,
    OffensivePlayAction,
)
from src.ui.football_ai_team_colors import NEUTRAL_OPPONENT
from src.ui.football_match_badges import PLAYER_TYPES_BY_PERK, perk_badges
from src.ui.football_match_events import (
    CLOCK_RAN_OUT_NOTE,
    CLOCK_STOPPED_NOTE,
    Outcome,
    outcome,
)
from src.ui.football_match_drive import PAUSED_LABEL
from src.ui.football_match_kick import kick_button_rect
from src.ui.football_match_layout import STRIP_RECT
from src.ui.football_match_lines import PlayLineKind
from src.ui.football_match_outcome import (
    DEFENSE_PROMPT,
    DEFENSE_SUBLINE,
    StripAction,
    box_lines,
    draw_outcome_strip,
)
from tests.perk_helpers import match as perk_match
from src.ui.football_ui_kit import text_audit

# Player perks are paused in the game until step 25; their code is kept working here.
pytestmark = pytest.mark.usefixtures("player_perks_on")

A, B = FootballTeamSide.TEAM_A, FootballTeamSide.TEAM_B
HUMAN = "Northern Saskatchewan Polytechnic Huskies"  # 41 characters
RIVAL = "Northwestern Wildcat Mountaineering Club"  # 40 characters
REPLAY_LABEL = "REPLAYING · PLAY 24 · [S] SKIP"
OFFENSE_PROMPT = "YOUR BALL · PLAY AN OFFENSE CARD"
SCOUTING = f"SCOUTING · {RIVAL.upper()} SHOW NO CLEAR LEAN"


def _longest_perks():
    """The two perks whose badges are the widest, and the match to draw them from."""
    pygame.font.init()
    activations = [
        FootballPerkActivation(kind, A, value=12.0, applied=applied)
        for kind in PLAYER_TYPES_BY_PERK for applied in (False, True)
    ]
    state = perk_match()

    def width(activation) -> int:
        told = Outcome("", "", PlayLineKind.RUN, perks=(activation,))
        badge = perk_badges(told, state, {}, NEUTRAL_OPPONENT)[0]
        return max(len(badge.name), len(badge.effect))

    first = max(activations, key=width)
    second = max((item for item in activations if item.kind is not first.kind), key=width)
    return state, (first, second)


def _event(play: OffensivePlayAction, possession: FootballTeamSide, **result) -> FootballMatchEvent:
    points = result.pop("points", 0)
    scoring = result.pop("scoring", None)
    play_result = FootballPlayResult(offensive_play=play, clock_seconds_used=18, points_scored=points,
                                     **{"yards_gained": 6.0, **result})
    return FootballMatchEvent(
        sequence=1, action=play, team_a_score=0, team_b_score=0, possession=possession,
        offense_field_position=40.0, down=2, yards_to_go=4.0, game_clock_seconds=600, period=1,
        status=FootballMatchStatus.IN_PROGRESS, clock_seconds_used=18, play_result=play_result,
        points_scored=points, scoring_team=scoring,
    )


KINDS = {
    "gain": {},
    "breakaway": {"yards_gained": 45.0, "breakaway": True},
    "incomplete": {"incomplete": True, "yards_gained": 0.0},
    "touchdown": {"yards_gained": 45.0, "points": 6, "scoring": "offense"},
    "interception": {"turnover": True, "possession_changed": True,
                     "turnover_type": FootballTurnoverType.INTERCEPTION},
    "fumble": {"turnover": True, "possession_changed": True, "turnover_type": FootballTurnoverType.FUMBLE},
    "downs": {"turnover_on_downs": True, "possession_changed": True, "yards_gained": 2.0},
}
PERIOD_END = f"{CLOCK_RAN_OUT_NOTE} · END OF REGULATION"
# The clock reason and period end the strip adds after the detail (outcome's ``tail``).
TAILS = ("", "5 S · INCOMPLETE", CLOCK_STOPPED_NOTE, f"{CLOCK_RAN_OUT_NOTE} · HALFTIME", PERIOD_END)
GIVES_UP_THE_BALL = ("interception", "fumble", "downs")


def _outcomes(plays=tuple(OffensivePlayAction), kinds=tuple(KINDS), tails=TAILS, rival=None):
    """(outcome, kind, side, tail) for synthetic snaps: the human's (no WHY), and the
    rival's with each WHY reason; both teams have the longest names."""
    for play in plays:
        for kind in kinds:
            for side, why in ((A, ""), (B, "RAN INTO YOUR CALL"), (B, "THEIR QB TIRED")):
                spec = dict(KINDS[kind])
                if spec.get("scoring") == "offense":
                    spec["scoring"] = side
                event = _event(play, side, **spec)
                for tail in tails:
                    if tail.startswith("5 S") and kind != "incomplete":
                        continue
                    base = outcome(event, None, HUMAN, rival or RIVAL, why=why)
                    shown = replace(base, detail=f"{base.detail} · {tail}", tail=tail) if tail else base
                    yield shown, kind, side, tail


def _can_precede(mode: str, kind: str, side: FootballTeamSide, tail: str) -> bool:
    """Whether the strip can show this snap while the human chooses in ``mode``: a
    snap that ends a period or scores is followed by a kick or a toss, not a choice;
    a defense call follows only the human's snap that gave up the ball."""
    if mode in ("replay", "paused"):
        return True
    if kind == "touchdown" or tail.startswith(CLOCK_RAN_OUT_NOTE + " · "):
        return False
    if mode == "defense":
        return side is A and kind in GIVES_UP_THE_BALL
    return side is A and kind not in GIVES_UP_THE_BALL or side is B and kind in GIVES_UP_THE_BALL


def _modes():
    kick = kick_button_rect(STRIP_RECT)
    yield "replay", {"prompt": "", "playback_label": REPLAY_LABEL}
    yield "paused", {"prompt": "", "playback_label": PAUSED_LABEL, "paused": True}
    yield "fourth", {"prompt": "4TH DOWN · MAKE THE CALL", "playback_label": None, "actions": [
        StripAction("GO FOR IT", lambda: None), StripAction("PUNT", lambda: None),
        StripAction("FIELD GOAL · 45 YDS", lambda: None)]}
    yield "offense", {"prompt": OFFENSE_PROMPT, "playback_label": None,
                      "reserve_right": STRIP_RECT.right - kick.left - 10}
    yield "defense", {"prompt": DEFENSE_PROMPT, "playback_label": None,
                      "sub_lines": (DEFENSE_SUBLINE, SCOUTING)}


def _check(outcomes) -> None:
    pygame.font.init()
    surface = pygame.Surface((1280, 720))
    state, perks = _longest_perks()
    checked = set()
    for result, kind, side, tail in outcomes:
        for count in (0, 1, 2):
            shown = replace(result, perks=perks[:count])
            badges = perk_badges(shown, state, {}, NEUTRAL_OPPONENT)
            for mode, kwargs in _modes():
                if not _can_precede(mode, kind, side, tail):
                    continue
                checked.add(mode)
                with text_audit() as records:
                    view = draw_outcome_strip(surface, STRIP_RECT, shown, elapsed_ms=2000, badges=badges,
                                              **{"actions": [], **kwargs})
                texts = [text for text, _rect, _container in records]
                where = (mode, count, shown.play, shown.detail, shown.why, texts)
                for text, drawn, _container in records:
                    assert "..." not in text and "\u2026" not in text, where
                    assert STRIP_RECT.contains(drawn), (where, text, drawn)
                name, details = box_lines(shown)
                assert texts.count(name) == 1 and name == shown.play, where
                # Exactly one of the detail's versions, whole; the full one without a badge.
                joined = " ".join(texts)
                choices = [" ".join(filter(None, (text, " · " if text and why else "", why)))
                           for text, why in details]
                fits = [index for index, text in enumerate(choices) if text in joined]
                assert fits, where
                if not count and mode == "replay":
                    assert fits[0] <= 1, where  # at most the team's name gave way
                assert len(view.badges) == min(count, len(view.badges)) and bool(view.badges) == bool(count)
                for badge, _rect in view.badges:
                    assert badge.name in texts and badge.effect in texts, where
                assert ("1/2" in texts or "2/2" in texts) == (view.turns == 2), where
                label = kwargs["playback_label"] or kwargs["prompt"]
                assert label in texts, where
                for line in kwargs.get("sub_lines", ()):
                    assert line in texts, where
                # Nothing drawn overlaps anything else on the strip.
                boxes = [drawn for text, drawn, _c in records
                         if not any(rect.contains(drawn) for _b, rect in view.badges)]
                boxes += [rect for _b, rect in view.badges] + view.buttons
                for index, box in enumerate(boxes):
                    for other in boxes[index + 1:]:
                        assert not box.colliderect(other), (where, box, other)
    assert checked == {"replay", "paused", "offense", "defense", "fourth"}


def test_the_strip_keeps_the_name_and_badges_whole_quick() -> None:
    longest = max(OffensivePlayAction, key=lambda play: len(OFFENSIVE_PLAY_CATALOG[play.value].name))
    _check(_outcomes(plays=(longest, OffensivePlayAction.DEEP_PASS_OL),
                     kinds=("touchdown", "incomplete", "gain", "interception")))


@pytest.mark.slow
def test_the_strip_keeps_every_name_and_badge_whole() -> None:
    _check(_outcomes())
