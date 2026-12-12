"""The outcome strip's lower line (the detail and any WHY reason) and the perk
callout pill stay whole for every real play with the longest team names, with and
without a callout, while replaying and while choosing (plan step 21 fix)."""

from __future__ import annotations

from dataclasses import replace

import pygame
import pytest

from src.engine.football import (
    FootballMatchEvent,
    FootballPerkActivation,
    FootballPlayResult,
)
from src.engine.football_ai_teams import AI_TEAM_CATALOG
from src.engine.football_decks import DEFENSIVE_SCHEME_CATALOG, OFFENSIVE_PLAY_CATALOG
from src.engine.football_enums import (
    FootballMatchStatus,
    FootballTeamSide,
    FootballTurnoverType,
    OffensivePlayAction,
)
from src.ui.football_match_events import (
    CLOCK_RAN_OUT_NOTE,
    CLOCK_STOPPED_NOTE,
    outcome,
)
from src.ui.football_match_kick import kick_button_rect
from src.ui.football_match_layout import STRIP_RECT
from src.ui.football_match_outcome import (
    GREEN_DOG_KEEP,
    GREEN_DOG_PROMPT,
    StripAction,
    draw_strip_button,
    DEFENSE_PROMPT,
    DEFENSE_SUBLINE,
    draw_outcome_strip,
)
from src.ui.football_player_perks import PLAYER_TYPES_BY_PERK, activation_callout
from src.ui.football_ui_kit import text_audit
from src.ui.widgets import Button

A, B = FootballTeamSide.TEAM_A, FootballTeamSide.TEAM_B
HUMAN = "Northern Saskatchewan Polytechnic Huskies"  # 41 characters
RIVAL = "Northwestern Wildcat Mountaineering Club"  # 40 characters
REPLAY_LABEL = "REPLAYING · PLAY 10 OF 10 · [S] SKIP"
OFFENSE_PROMPT = "YOUR BALL · PLAY AN OFFENSE CARD"
SCOUTING = f"SCOUTING · {RIVAL.upper()} SHOW NO CLEAR LEAN"


def _longest_callout() -> str:
    pygame.font.init()
    callouts = [
        activation_callout(FootballPerkActivation(kind, A, value=12.0, applied=applied))
        for kind in PLAYER_TYPES_BY_PERK for applied in (False, True)
    ]
    return max(callouts, key=len)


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
    if mode == "replay":
        return True
    if kind == "touchdown" or tail.startswith(CLOCK_RAN_OUT_NOTE + " · "):
        return False
    if mode == "defense":
        return side is A and kind in GIVES_UP_THE_BALL
    return side is A and kind not in GIVES_UP_THE_BALL or side is B and kind in GIVES_UP_THE_BALL


def _modes():
    kick = kick_button_rect(STRIP_RECT)
    yield "replay", {"prompt": "", "playback_label": REPLAY_LABEL}
    yield "offense", {"prompt": OFFENSE_PROMPT, "playback_label": None,
                      "reserve_right": STRIP_RECT.right - kick.left - 10}
    yield "defense", {"prompt": DEFENSE_PROMPT, "playback_label": None,
                      "sub_lines": (DEFENSE_SUBLINE, SCOUTING)}


def _draw_buttons(surface, rects, actions) -> None:
    """The strip's buttons as the match screen draws them (labels audited)."""
    for index, (box, action) in enumerate(zip(rects, actions)):
        button = Button(action.label, action.callback, box, variant=action.variant)
        draw_strip_button(surface, button, shortcut=index + 1, focused=False, hovered=False,
                          pressed=False)


def _check(outcomes) -> None:
    pygame.font.init()
    surface = pygame.Surface((1280, 720))
    callout = _longest_callout()
    checked = set()
    for result, kind, side, tail in outcomes:
        for with_callout in (False, True):
            shown = replace(result, callouts=(callout, callout)) if with_callout else result
            for mode, kwargs in _modes():
                if not _can_precede(mode, kind, side, tail):
                    continue
                checked.add(mode)
                with text_audit() as records:
                    draw_outcome_strip(surface, STRIP_RECT, shown, actions=[], elapsed_ms=2000, **kwargs)
                texts = [text for text, _rect, _container in records]
                where = (mode, with_callout, shown.detail, shown.why, texts)
                for text, drawn, _container in records:
                    assert "..." not in text and "\u2026" not in text, where
                    assert STRIP_RECT.contains(drawn), (where, text, drawn)
                joined = " ".join(texts)
                assert shown.headline in texts and shown.detail in joined, where
                if shown.why:
                    assert shown.why in texts, where
                if with_callout:
                    assert f"{callout}  2/2" in texts, where  # two perks on one play take turns
                label = kwargs["playback_label"] or kwargs["prompt"]
                assert label in texts, where
                for line in kwargs.get("sub_lines", ()):
                    assert line in texts, where
                # Nothing drawn overlaps anything else on the strip.
                boxes = [drawn for _t, drawn, _c in records]
                for index, box in enumerate(boxes):
                    for other in boxes[index + 1:]:
                        assert not box.colliderect(other), (where, box, other)
    assert checked == {"replay", "offense", "defense"}


# Green Dog comes after a rival 3rd/4th-down conversion, so the strip shows a rival
# snap: a catalog rival's name, a first down, its clock note and WHY reason. Its
# buttons keep the active call and offer two swaps (the longest real names).
CATALOG_RIVAL = max((team.name for team in AI_TEAM_CATALOG), key=len)
SCHEME_NAMES = sorted((definition.name.upper() for definition in DEFENSIVE_SCHEME_CATALOG.values()),
                      key=len, reverse=True)
GREEN_DOG_ACTIONS = [
    StripAction(f"{GREEN_DOG_KEEP} {SCHEME_NAMES[0]}", lambda: None, "strip-primary"),
    StripAction(f"SWAP · {SCHEME_NAMES[0]}", lambda: None),
    StripAction(f"SWAP · {SCHEME_NAMES[1]}", lambda: None),
]


def _check_green_dog(outcomes) -> None:
    pygame.font.init()
    surface = pygame.Surface((1280, 720))
    callout = _longest_callout()
    count = 0
    for result, kind, side, tail in outcomes:
        if side is not B or kind not in ("gain", "breakaway") or tail.startswith(CLOCK_RAN_OUT_NOTE + " · "):
            continue
        result = replace(result, headline=f"{result.headline} · FIRST DOWN")
        for with_callout in (False, True):
            shown = replace(result, callouts=(callout,)) if with_callout else result
            with text_audit() as records:
                rects = draw_outcome_strip(surface, STRIP_RECT, shown, prompt=GREEN_DOG_PROMPT,
                                           actions=GREEN_DOG_ACTIONS, playback_label=None,
                                           elapsed_ms=0)
                _draw_buttons(surface, rects, GREEN_DOG_ACTIONS)
            count += 1
            texts = [text for text, _rect, _container in records]
            where = (with_callout, shown.headline, shown.detail, texts)
            for text, drawn, _container in records:
                assert "..." not in text and "\u2026" not in text, where
                assert STRIP_RECT.contains(drawn), (where, text, drawn)
            for box in rects:
                assert STRIP_RECT.contains(box), (where, box)
            for expected in (shown.headline, GREEN_DOG_PROMPT, *(a.label for a in GREEN_DOG_ACTIONS)):
                assert expected in texts, (where, expected)
            assert shown.detail in " ".join(texts), where
            if with_callout:
                assert callout in texts, where
            # Text off the buttons never touches a button or other text.
            labels = {action.label for action in GREEN_DOG_ACTIONS} | {"1", "2", "3"}
            boxes = [drawn for text, drawn, _c in records if text not in labels] + list(rects)
            for index, box in enumerate(boxes):
                for other in boxes[index + 1:]:
                    assert not box.colliderect(other), (where, box, other)
    assert count


def test_the_green_dog_strip_keeps_its_text_and_buttons_whole_quick() -> None:
    longest = max(OffensivePlayAction, key=lambda play: len(OFFENSIVE_PLAY_CATALOG[play.value].name))
    _check_green_dog(_outcomes(plays=(longest,), kinds=("gain", "breakaway"), rival=CATALOG_RIVAL))


@pytest.mark.slow
def test_the_green_dog_strip_keeps_its_text_and_buttons_whole() -> None:
    _check_green_dog(_outcomes(kinds=("gain", "breakaway"), rival=CATALOG_RIVAL))


def test_the_strip_keeps_the_detail_and_callout_whole_quick() -> None:
    longest = max(OffensivePlayAction, key=lambda play: len(OFFENSIVE_PLAY_CATALOG[play.value].name))
    _check(_outcomes(plays=(longest, OffensivePlayAction.PA_PASS),
                     kinds=("touchdown", "incomplete", "gain", "interception")))


@pytest.mark.slow
def test_the_strip_keeps_every_detail_and_callout_whole() -> None:
    _check(_outcomes())
