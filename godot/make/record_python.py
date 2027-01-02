"""Plays random matches in the game's own practice match and records every die, choice, snap, and result, so
tests/compare_python.gd can play them again by the Godot rules. It also writes down every play's numbers for each push and
scheme. Who faces whom and stamina are no longer the same game, so a snap's own numbers go along with it. From the project folder:

PYTHONDONTWRITEBYTECODE=1 .venv/bin/python godot/make/record_python.py OUT.json [matches]
"""

import json
import sys
from pathlib import Path
from random import Random

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from src.engine import practice_ai as ai  # noqa: E402
from src.engine.football_enums import FootballCardFamily as F  # noqa: E402
from src.engine.practice_match import Phase, PracticeMatch, Side  # noqa: E402
from src.engine.practice_rules import DEFENDERS, LEADS, even_card, pushed, read_scheme, scheme_yards  # noqa: E402
from src.engine.practice_teams import TEAMS, pick_rival  # noqa: E402

PLAYS = [F.INSIDE_RUN, F.OUTSIDE_RUN, F.SHORT_PASS, F.DEEP_PASS]


class Recorded:
    """A stream that writes down what it gave."""

    def __init__(self, dice):
        self.dice, self.log = dice, []

    def _keep(self, value):
        self.log.append(value)
        return value

    def random(self):
        return self._keep(self.dice.random())

    def randint(self, low, high):
        return self._keep(self.dice.randint(low, high))

    def gauss(self, middle, spread):
        return self._keep(self.dice.gauss(middle, spread))

    def shuffle(self, cards):
        self.dice.shuffle(cards)
        self.log.append([card.copy_id for card in cards])

    def choices(self, options, weights):
        at = self.dice.choices(range(len(options)), weights)[0]
        self.log.append(at)
        return [options[at]]


def team(which):
    return {"cards": [{"id": c.copy_id, "family": PLAYS.index(c.family), "effect": effect(c)} for c in which.cards],
            "offense": [which.power[LEADS[f]] for f in PLAYS], "defense": [which.power[DEFENDERS[f]] for f in PLAYS],
            "offense_perks": [""] * 4, "defense_perks": [""] * 4}


def effect(card):
    return {"last_two": "LAST 2:00"}.get(card.effect.value, card.effect.value.replace("_", " ").upper()) if card.effect else ""


def scene(s):
    return [int(s.ball is Side.RIVAL), s.spot, s.down, s.to_go, s.clock, s.half, *s.score]


def numbers(c):
    return [c.low, c.high, c.big_play, c.turnover, c.miss, c.loss]


def record(seed):
    mine = TEAMS[seed % 3]
    match, rng = PracticeMatch(mine, pick_rival(seed), seed), Random(seed)
    streams = {"plays": Recorded(match._dice), "kicks": Recorded(match._kicks), "rival_plays": Recorded(match._ai_plays),
               "rival_schemes": Recorded(match._ai_schemes), "deck": Recorded(match._teams[Side.YOU].deck_rng),
               "rival_deck": Recorded(match._teams[Side.RIVAL].deck_rng)}
    match._dice, match._kicks, match._ai_plays, match._ai_schemes = (
        streams[name] for name in ("plays", "kicks", "rival_plays", "rival_schemes"))
    match._teams[Side.YOU].deck_rng, match._teams[Side.RIVAL].deck_rng = streams["deck"], streams["rival_deck"]
    toss, steps, snaps, roll = int(match.kicker is Side.RIVAL), [], [], match.roll

    def rolled(card, dice):
        snaps.append([card.card.copy_id, *numbers(card)])
        return roll(card, dice)

    match.roll = rolled
    while match.phase is not Phase.OVER:
        hand, kicks = [[c.card.copy_id, c.seconds] for c in match.hand()], [match.can_punt(), match.can_field_goal()]
        if match.phase is Phase.KICK:
            choice, events = ["kick"], match.kick()
        elif match.phase is Phase.SCHEME:
            family = rng.choice(PLAYS)
            choice, events = ["scheme", PLAYS.index(family)], match.choose_scheme(family)
        elif match.can_field_goal() and rng.random() < 0.6:
            choice, events = ["field_goal"], match.field_goal()
        elif match.can_punt() and rng.random() < 0.6:
            choice, events = ["punt"], match.punt()
        else:
            card = rng.choice(match.hand()).card.copy_id
            choice, events = ["play", card], match.play(card)
        steps.append({"choice": choice, "hand": hand, "kicks": kicks, "events": [
            [e.kind, int(e.side is Side.RIVAL), e.yards, e.end.value if e.end else "", *scene(e.before), *scene(e.after)] for e in events]})
    r = match.rival
    return {"seed": seed, "team": team(mine), "toss": toss, "steps": steps, "snaps": snaps, "streams": {k: v.log for k, v in streams.items()},
            "rival": {"run_heavy": r.run_heavy, "blitz_heavy": r.blitz_heavy, "team": team(r.team)}}


if __name__ == "__main__":
    count = int(sys.argv[2]) if len(sys.argv) > 2 else 150
    odds = [round(100 * ai.field_goal_chance(spot)) for spot in range(101)]
    moved = [[numbers(pushed(even_card(play), push)) for push in range(-20, 21)] for play in PLAYS]
    matrix = [[numbers(pushed(even_card(play), scheme_yards(read_scheme(scheme, used_last_drive=False, wear_down=0), play)))
               for play in PLAYS] for scheme in PLAYS]
    Path(sys.argv[1]).write_text(json.dumps({"field_goals": odds, "pushed": moved, "matrix": matrix,
        "matches": [record(seed) for seed in range(count)]}))
