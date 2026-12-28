"""The practice match rival's choices. It plays by the user's rules and guesses like a person:
it never gets the user's scheme or hand (``PracticeMatch`` only passes what is listed here)."""

from __future__ import annotations

from collections.abc import Mapping
from random import Random

from src.engine.football_enums import FootballCardFamily
from src.engine.football_kicking import field_goal_distance_for_position, field_goal_success_probability
from src.engine.practice_rules import CardReading, SchemeReading, pushed
from src.engine.practice_teams import PracticeRival

LIKED_PLAY = 1.0  # yards its own type of play is worth extra to it
KEEP_LABEL = 4.0  # ... and while its label is in danger of not being true
MISTAKES = 0.5  # how far its guesses wander: a higher number is a sloppier rival
REACHES = 3  # what a first down is worth extra to it, in yards
OTHER_SCHEME = 0.45  # how often it calls the other type of scheme, when its label allows that
LAST_CHANCE_SECONDS = 30


def expected_gain(card: CardReading) -> float:
    """Average yards, with a turnover counted as a lost drive."""
    big = sum(card.play.big_yards) / 2
    kept = 100 - card.turnover - card.miss - card.loss
    return (kept * card.average + card.big_play * big - card.loss * sum(card.play.loss_yards) / 2
            - 25 * card.turnover) / 100


def choose_card(rival: PracticeRival, hand: tuple[CardReading, ...], to_go: int,
                seen: Mapping[FootballCardFamily, int], past: tuple[FootballCardFamily, ...],
                rng: Random) -> CardReading:
    """``hand`` is read without the user's scheme or defenders: it doesn't know its own green box. It only
    remembers its results: ``seen`` is how far each play it ran this drive ended from what it
    expected. ``past`` is every play it called: its label's type always leads by two or more."""
    own = sum(family.is_run is rival.run_heavy for family in past)
    keep_to_type = own - (len(past) - own) < 3

    def worth(card: CardReading) -> float:
        now = pushed(card, card.push + seen.get(card.card.family, 0))
        liked = (KEEP_LABEL if keep_to_type else LIKED_PLAY) if card.card.family.is_run is rival.run_heavy else 0.0
        reaches = REACHES if now.average >= to_go else 0.0
        return expected_gain(now) + liked + reaches + rng.gauss(0.0, MISTAKES)

    return max(hand, key=worth)


def choose_scheme(rival: PracticeRival, schemes: tuple[SchemeReading, ...],
                  past: tuple[FootballCardFamily, ...], rng: Random) -> SchemeReading:
    """Mostly its label's type, so the label is true in every match: the other type only while
    its own leads by two or more. Between the two of a type it leans to the rested one."""
    own = sum(family.is_run is rival.blitz_heavy for family in past)
    run = rival.blitz_heavy
    if own - (len(past) - own) >= 2 and rng.random() < OTHER_SCHEME:
        run = not run
    options = [scheme for scheme in schemes if scheme.family.is_run is run]
    return rng.choices(options, [scheme.stops ** 2 + 1 for scheme in options])[0]


def field_goal_chance(spot: int) -> float:
    return field_goal_success_probability(field_goal_distance_for_position(spot))


def fourth_down(spot: int, to_go: int, clock: int, half: int, lead: int) -> str:
    """"punt", "field_goal", or "go"."""
    chance = field_goal_chance(spot)
    late = half == 2 and clock <= 120 and lead < 0
    if late:
        return "field_goal" if lead >= -3 and chance >= 0.35 else "go"
    if half > 2 and chance >= 0.35:
        return "field_goal"  # overtime: any score wins
    if chance >= 0.55:
        return "go" if to_go <= 1 else "field_goal"
    if spot >= 55 and to_go <= 3:
        return "go"
    return "field_goal" if chance >= 0.4 else "punt"


def last_chance_kick(spot: int, clock: int, half: int, lead: int) -> bool:
    """A field goal before the half runs out, on any down."""
    if half > 2 or clock > LAST_CHANCE_SECONDS or field_goal_chance(spot) < 0.35:
        return False
    return half == 1 or -3 <= lead <= 0
