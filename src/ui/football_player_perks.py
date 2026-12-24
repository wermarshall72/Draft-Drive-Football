"""Single source for specialist-perk wording: card line, full rules, callouts, notes.

Every string is built from the perk's own ``values`` (``src/engine/football_player_catalog.py``),
so the wording cannot drift from the engine. The card line (at most 60 characters)
appears on draft cards and Depth Chart fronts; the full rules appear in the draft
card's perk box, on Depth Chart backs, and in inspect panels. Callouts and preview
notes describe one ``FootballPerkActivation``.
"""

from __future__ import annotations

from src.engine.football import FootballPerkActivation
from src.engine.football_enums import FootballPlayerPerkKind as K, FootballPosition
from src.engine.football_player_catalog import (
    FootballPerkLimit,
    FootballPlayerPerk,
    PLAYER_TYPES_BY_PERK,
    player_perk,
)

CARD_LINE_LIMIT = 60
MINUS = "−"

POSITION_SHORT = {
    FootballPosition.QB: "QB",
    FootballPosition.RB: "RB",
    FootballPosition.WR: "WR",
    FootballPosition.O_LINE: "OL",
    FootballPosition.D_LINE: "DL",
    FootballPosition.LINEBACKERS: "LB",
    FootballPosition.CORNERBACKS: "CB",
    FootballPosition.SAFETIES: "S",
}


def _n(value: float) -> str:
    return f"{value:g}"


def _pct(value: float) -> str:
    return f"{round(abs(value) * 100, 4):g}%"


def _yd(value: float) -> str:
    return f"{_n(value)} {'yard' if value == 1 else 'yards'}"


def _clock(seconds: float) -> str:
    minutes, rest = divmod(int(seconds), 60)
    return f"{minutes}:{rest:02d}"


def _ordinal(value: float) -> str:
    number = int(value)
    suffix = "th" if 10 <= number % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(number % 10, "th")
    return f"{number}{suffix}"


# kind -> (card line, full rules); each receives the perk's values mapping.
_WORDING = {
    K.HOT_HAND: (
        lambda v: f"Each TD the QB is in on: QB +{_n(v['power'])} power this game",
        lambda v: f"Each time a play your QB leads scores a "
                  f"touchdown, your QB gets +{_n(v['power'])} power for the rest of that game, "
                  "with no cap. Back to normal next game. Two-point tries and challenged plays "
                  "don't count.",
    ),
    K.OPTION_LEDGER: (
        lambda v: f"{_ordinal(v['families'])} different play family in a drive: draw {_n(v['cards'])} (1/game)",
        lambda v: f"When you snap your {_ordinal(v['families'])} different play family in one "
                  f"drive, draw {_n(v['cards'])} offensive cards. Once per game.",
    ),
    K.HURRY_UP_CAPTAIN: (
        lambda v: f"Final {_clock(v['window_seconds'])} of a half: completions use {_n(v['seconds'])} seconds",
        lambda v: f"A completed pass with "
                  f"{_clock(v['window_seconds'])} or less left in either half uses at most "
                  f"{_n(v['seconds'])} seconds. Every such play; regulation only.",
    ),
    K.WAKES_UP_LATE: (
        lambda v: f"QB {MINUS}{_n(v['penalty'])} power in the 1st half, +{_n(v['power'])} in the 2nd and OT",
        lambda v: f"Your QB gets {MINUS}{_n(v['penalty'])} power in the 1st half and "
                  f"+{_n(v['power'])} power in the 2nd half and overtime, on every play it "
                  "leads. Not on two-point tries.",
    ),
    K.POCKET_PRESENCE: (
        lambda v: f"From snap {_n(v['from_snap'])} of a drive: QB +{_n(v['power'])} power",
        lambda v: f"On the {_ordinal(v['from_snap'])} and later snaps of a drive (not two-point "
                  f"tries), your QB gets +{_n(v['power'])} power. Lasts the rest of the drive.",
    ),
    K.CLOSER: (
        lambda v: f"Last {_clock(v['window_seconds'])} of each half: QB +{_n(v['power'])} power",
        lambda v: f"With {_clock(v['window_seconds'])} or less left in the 1st half or the 2nd "
                  f"half, your QB gets +{_n(v['power'])} power on every play it leads. "
                  "Regulation only: not in overtime or on two-point "
                  "tries.",
    ),
    K.CHECKDOWN: (
        lambda v: f"After an incompletion: next RB play +{_n(v['yards'])} yards",
        lambda v: f"After your pass falls incomplete, if your next snap this drive is an RB "
                  f"play and not a turnover, it gains "
                  f"+{_yd(v['yards'])}. Next snap only.",
    ),
    K.MOMENTUM: (
        lambda v: f"Each RB first down or TD: RB +{_n(v['power'])} power (up to +{_n(v['cap'])})",
        lambda v: f"Each time a play your RB leads earns "
                  f"a first down or a touchdown, your RB gets +{_n(v['power'])} power for the rest "
                  f"of the game, up to +{_n(v['cap'])}. Two-point tries and challenged plays "
                  "don't count.",
    ),
    K.ORBIT_BREAKAWAY: (
        lambda v: f"Completed Screen: {_pct(v['chance'])} chance of +{_n(v['yards'])} yards (1/half)",
        lambda v: f"When your Short Pass is completed without a breakaway, roll a "
                  f"{_pct(v['chance'])} chance of +{_yd(v['yards'])} (it can pass 25 yards; "
                  "defensive caps apply after). Once per half, spent only when it hits.",
    ),
    K.OUTLET_REPEAT: (
        lambda v: "Screen first down: keep the card (1/drive)",
        lambda v: "When your Short Pass earns a first down or a touchdown, the card returns to "
                  "your hand instead of the discard pile, with no replacement draw. Once per drive.",
    ),
    K.DOWNHILL: (
        lambda v: f"Inside Run after an RB play: +{_n(v['yards'])} yard (+{_n(v['run_yards'])} after a run)",
        lambda v: f"Your Inside Run on the snap right after a play your RB "
                  f"leads in the same drive gains +{_yd(v['yards'])}, or +{_yd(v['run_yards'])} "
                  "if that snap was a run. Not on turnovers. Every such snap.",
    ),
    K.FALL_FORWARD: (
        lambda v: f"Inside Run under {_n(v['yards'])} yard gains {_n(v['yards'])} instead (1/drive)",
        lambda v: f"When your non-turnover Inside Run would gain under {_yd(v['yards'])} "
                  f"(including a tackle for loss), it gains exactly {_yd(v['yards'])}. This also "
                  "prevents a safety. Once per drive.",
    ),
    K.DECOY: (
        lambda v: f"WR plays: the other player on the play gets +{_n(v['power'])} power",
        lambda v: f"On every play your WR leads, the other "
                  f"player on the play (RB, O-line, or QB) gets +{_n(v['power'])} power. Not on "
                  "two-point tries.",
    ),
    K.CONTESTED_CATCH: (
        lambda v: "Failed Deep pass: reroll the catch (1/game)",
        lambda v: "When your Deep Pass rolls incomplete or intercepted, reroll the catch once "
                  "with the same odds; the yards are kept and the second result stands. "
                  "Once per game.",
    ),
    K.MOVE_THE_STICKS: (
        lambda v: f"Screen catch {_n(v['yards'])} yds or less shy: move the chains (1/half)",
        lambda v: f"When your completed Short Pass ends {_yd(v['yards'])} or less short of the "
                  "line to gain (any down, not goal-to-go), it gains exactly enough for a first "
                  "down. Once per half.",
    ),
    K.MOTION_JUMP: (
        lambda v: f"First WR play of each drive: WR +{_n(v['power'])} power",
        lambda v: f"On the first snap of each drive that your WR leads, "
                  f"the WR gets +{_n(v['power'])} power. Once per drive.",
    ),
    K.PYLON_REACH: (
        lambda v: f"WR catch ending inside the {_n(v['yards'])} scores (1/game)",
        lambda v: f"When a completed pass your WR leads would end inside the rival "
                  f"{_n(v['yards'])} without scoring, it is a touchdown. Once per game.",
    ),
    K.RELEASE_READ: (
        lambda v: f"Deep Pass of {_n(v['yards'])}+ yds: rival swaps a random scheme (1/drive)",
        lambda v: f"When your completed Deep Pass gains {_n(v['yards'])}+ yards, the rival "
                  "discards a random scheme from its hand and draws a replacement. The active "
                  "scheme is unaffected. Once per drive.",
    ),
    K.PASS_PRO: (
        lambda v: "First interception each game is incomplete instead",
        lambda v: "The first time your pass would be intercepted, it is incomplete instead "
                  "(5 seconds; the down advances). Once per game.",
    ),
    K.TEMPO_READ: (
        lambda v: f"Option first down: draw {_n(v['cards'])} (1/drive)",
        lambda v: f"When your Option earns a first down, draw {_n(v['cards'])} offensive "
                  "card. Once per drive.",
    ),
    K.FOUR_MINUTE_DRILL: (
        lambda v: f"Leading in 2nd half: Inside Runs use +{_n(v['seconds'])} seconds",
        lambda v: f"Your non-turnover Inside Run in the second half while you lead uses "
                  f"+{_n(v['seconds'])} seconds of clock. Every such run.",
    ),
    K.PULL_LEAD: (
        lambda v: f"3rd/4th & {_n(v['distance'])} or less, O-line play: O-line +{_n(v['power'])} power",
        lambda v: f"On 3rd or 4th down with {_yd(v['distance'])} or less to go, on a play your "
                  f"O-line leads, the O-line gets "
                  f"+{_n(v['power'])} power. Every such snap.",
    ),
    K.SCREEN_WALL: (
        lambda v: f"Completed Deep Pass: rival D-line {MINUS}{_n(v['power'])} power this drive",
        lambda v: f"After your Deep Pass is completed, the rival D-line gets "
                  f"{MINUS}{_n(v['power'])} power on every later snap of this drive where it "
                  "leads. Once per drive; ends when possession changes.",
    ),
    K.BREATHING_ROOM: (
        lambda v: f"Drive starts at your {_n(v['threshold'])} or worse: +{_n(v['yards'])} yards",
        lambda v: f"When your drive starts at or inside your own {_n(v['threshold'])}, the ball "
                  f"moves {_yd(v['yards'])} upfield before the first snap; still 1st & 10. "
                  "Never in overtime.",
    ),
    K.FRESH_LEGS: (
        lambda v: f"D-line +{_n(v['power'])} power while it has {_n(v['bars'])}+ energy bars",
        lambda v: f"While your D-line has {_n(v['bars'])} or more energy bars, it gets "
                  f"+{_n(v['power'])} power whenever it leads your defense "
                  "call. Every such snap.",
    ),
    K.EDGE_SET: (
        lambda v: f"Rival's first snap of each drive: D-line +{_n(v['power'])} power",
        lambda v: f"On the rival's first snap of each drive, when your D-line leads "
                  f"(Inside Run, Screen, or Option call), the D-line gets +{_n(v['power'])} power. "
                  "Once per rival drive.",
    ),
    K.CONTAIN: (
        lambda v: f"Screens vs your D-line calls gain at most {_n(v['cap'])} yards",
        lambda v: f"A completed rival Short Pass gains at most {_yd(v['cap'])} when your "
                  "D-line leads the defense call, breakaways included. Every such snap.",
    ),
    K.COLLAPSE: (
        lambda v: "3rd-down stop: rival swaps a random play (1/drive)",
        lambda v: "When a rival 3rd-down snap ends with no first down, turnover, or score, the "
                  "rival discards a random offensive card and draws a replacement. Once per "
                  "rival drive.",
    ),
    K.KICK_RUSH: (
        lambda v: f"Rival punts, FGs, and extra points: +{_pct(v['block'])} block chance",
        lambda v: f"Rival punts, field goals, and extra points get +{_pct(v['block'])} block "
                  "chance (before the kicker's block-risk reduction on punts and field goals). "
                  "Blocks use the normal recovery and return rules.",
    ),
    K.STUNT_SACK: (
        lambda v: f"Incompletion vs your D-line call: sack, {MINUS}{_n(v['yards'])} (1/drive)",
        lambda v: f"When a rival pass would be incomplete while your D-line leads, it "
                  f"becomes a sack: {MINUS}{_yd(v['yards'])}, the card's full clock, and the "
                  "down advances. Once per rival drive.",
    ),
    K.FIT_AND_SHED: (
        lambda v: f"Rival gains {_n(v['yards'])} or less: draw a scheme (1/drive)",
        lambda v: f"When a rival non-turnover snap gains {_yd(v['yards'])} or less "
                  "(incompletions count) while your linebackers lead, draw "
                  f"{_n(v['cards'])} defense call. Once per rival drive.",
    ),
    K.CAPTAINS_ADJUSTMENT: (
        lambda v: f"Rival run first down: LB +{_n(v['power'])} power rest of drive",
        lambda v: f"After the rival earns a first down with any run, your linebackers get "
                  f"+{_n(v['power'])} power for the rest of that drive when they lead. "
                  "Once per rival drive.",
    ),
    K.HOLD_THE_LINE: (
        lambda v: f"3rd/4th-down first down by <{_n(v['margin'])} yds: stop short (1/half)",
        lambda v: f"When a rival 3rd- or 4th-down snap would earn a first down by under "
                  f"{_yd(v['margin'])} (not a touchdown), the ball is spotted "
                  f"{_n(v['short'])} yards short of the line: no first down. Once per half.",
    ),
    K.READ_KEYS: (
        lambda v: "See the rival's play hand when you pick a scheme",
        lambda v: "Whenever you choose a defense call, the rival's whole offensive hand is "
                  "shown to you. Every rival drive.",
    ),
    K.SHORT_FIELD: (
        lambda v: f"Rival punts or fails on 4th: your drive +{_n(v['yards'])} yards",
        lambda v: f"When a rival drive ends in a punt or a turnover on downs, your next drive "
                  f"starts {_yd(v['yards'])} further upfield, after any return.",
    ),
    K.GROWS_EACH_WEEK: (
        lambda v: f"+{_n(v['power'])} power for good after every game played",
        lambda v: f"Starts weaker than other linebackers. After every game it plays for your "
                  f"team this run (win or loss, playoffs included), it gains "
                  f"+{_n(v['power'])} power for the rest of the run, with no cap. A Bye Week is "
                  "not a game.",
    ),
    K.KEEP_IT_INBOUNDS: (
        lambda v: f"Leading in 2nd half: rival completions +{_n(v['seconds'])} seconds",
        lambda v: f"While you lead in the second half, each completed rival pass uses "
                  f"+{_n(v['seconds'])} seconds of clock. Every such play.",
    ),
    K.SIDELINE_HELP: (
        lambda v: f"Calls your CB does not lead: +{_n(v['power'])} power",
        lambda v: f"On a rival snap where your cornerbacks do not lead your defense "
                  f"call, the player who does gets "
                  f"+{_n(v['power'])} power. Every such snap.",
    ),
    K.NICKEL_LOCK: (
        lambda v: f"3rd down vs your CB scheme: CB +{_n(v['power'])} power",
        lambda v: f"On a rival 3rd-down snap when your cornerbacks lead the "
                  f"call, they get +{_n(v['power'])} power. Every such snap.",
    ),
    K.BRACKET: (
        lambda v: "Short Pass incompletion: rival discards a play (1/game)",
        lambda v: "When a rival Short Pass falls incomplete while your cornerbacks lead, "
                  "the rival discards a random offensive card with no replacement; its hand "
                  "stays one short until halftime. Once per game.",
    ),
    K.DEEP_LOCK: (
        lambda v: f"Your Deep schemes: rival catches gain at most {_n(v['cap'])}",
        lambda v: f"While your Deep-family scheme is active, a completed rival pass gains at "
                  f"most {_yd(v['cap'])} (after any offensive bonus, breakaways included). "
                  "Every such snap.",
    ),
    K.INSPIRE: (
        lambda v: f"While CB has {_n(v['bars'])}+ bars: other defenders +{_n(v['power'])} power",
        lambda v: f"While your cornerbacks have {_n(v['bars'])} or more energy bars, every other "
                  f"defensive player gets +{_n(v['power'])} power when they are in your defense "
                  "call. Every such snap.",
    ),
    K.LAST_LINE: (
        lambda v: f"Rival TD from {_n(v['distance'])}+ yds out: stopped at the 1 (1/game)",
        lambda v: f"When a rival snap from outside your {_n(v['distance'])} would score a "
                  "touchdown, the runner is stopped at your 1: a first down if the line to gain "
                  "was crossed, otherwise the next down. Once per game.",
    ),
    K.SAFETY_BLITZ: (
        lambda v: f"2nd/3rd-down pass vs Option call: +{_pct(v['incompletion'])} inc, +{_n(v['yards'])} on catch",
        lambda v: f"A rival pass on 2nd or 3rd down against your Option-family defense call "
                  f"gets +{_pct(v['incompletion'])} incompletion chance, but a completed pass "
                  f"gains +{_yd(v['yards'])}. Every such snap.",
    ),
    K.DOWNHILL_FILL: (
        lambda v: f"Inside Run vs your S call: safety +{_n(v['power'])} power",
        lambda v: f"On a rival Inside Run when your safeties lead the "
                  f"call, they get +{_n(v['power'])} power. Every such snap.",
    ),
    K.TIP_DRILL: (
        lambda v: "3rd/4th-down incompletion becomes an INT (1/game)",
        lambda v: "When a rival pass on 3rd or 4th down falls incomplete while your safeties "
                  "lead, it becomes an interception at the line of scrimmage. Once per game.",
    ),
    K.SUDDEN_CHANGE: (
        lambda v: f"Your takeaway: draw {_n(v['cards'])} play card for your drive",
        lambda v: f"When your defense makes a takeaway (interception, fumble, or turnover on "
                  f"downs, including perk-made ones), draw {_n(v['cards'])} offensive card. "
                  "Every takeaway.",
    ),
    K.RANGE_DENIAL: (
        lambda v: f"Rival field goals kick as if {_n(v['yards'])} yards longer",
        lambda v: f"Rival field-goal success is computed as if the kick were {_yd(v['yards'])} "
                  "longer. Every attempt.",
    ),
    # -- Very Rare Transfer perks (docs/transfers-proposal.md §4) -----------------
    K.SHORT_MEMORY: (
        lambda v: "QB play turned over: erased, no gain, you keep it (1/game)",
        lambda v: "The first time a play your QB is in would "
                  "be an interception or a lost fumble, the turnover is erased: a pass falls "
                  "incomplete, a run gains nothing, and you keep the ball as the down advances. "
                  "Pass Pro is used first if you have it. Not on two-point tries. Once per game.",
    ),
    K.SECOND_GEAR: (
        lambda v: f"RB run of {_n(v['yards'])}+ yards breaks away (1/game)",
        lambda v: f"When your run gains {_yd(v['yards'])} or more without a "
                  "fumble or a tackle for loss and didn't already break away, it breaks away: "
                  "the gain becomes the larger of the normal gain and a breakaway roll "
                  "(stopping at the goal line). Rival caps still apply. Once per game.",
    ),
    K.SPECTACULAR_GRAB: (
        lambda v: "3rd/4th-down WR incompletion: caught for a 1st down (1/game)",
        lambda v: "When a pass falls incomplete on 3rd or 4th down "
                  "(not goal-to-go), it's caught instead and gains at least the line to gain. "
                  "The defense's Hold the Line can still stop it short. Once per game.",
    ),
    K.PUSH_THE_PILE: (
        lambda v: f"3rd/4th & {_n(v['distance'])} or less: a short OL play still converts (1/half)",
        lambda v: f"On 3rd or 4th down with {_yd(v['distance'])} or less to go, when an Option or "
                  "Inside Run without a fumble, or a completed Deep Pass, ends short of "
                  "the line to gain, the ball is spotted at the line: a first down, or a "
                  "touchdown when it's goal-to-go. Not after a Wrecking Ball tackle or a sack. "
                  "Once per half.",
    ),
    K.WRECKING_BALL: (
        lambda v: "Rival's 3rd/4th-down run: tackled for a loss (1/game)",
        lambda v: "The rival's first run on 3rd or 4th down "
                  "that isn't fumbled is a tackle for loss, whatever your defense call. Not on "
                  "two-point tries. Once per game.",
    ),
    K.FILM_STUDY: (
        lambda v: "Rival's first 3rd-down snap of the game is stopped",
        lambda v: "The rival's first 3rd-down snap of the game counts as stopped by your "
                  "defense call, whatever you called (it is used even if your call already "
                  "stopped it). Once per game.",
    ),
    K.HOUSE_CALL: (
        lambda v: "Your first interception of the game is a pick-six",
        lambda v: "Your team's first interception of the game (not on a two-point try) is "
                  "returned for a touchdown. Once per game.",
    ),
    K.ANGLE_TACKLE: (
        lambda v: f"Rival breakaway: caught after {_n(v['yards'])} yards (1/half)",
        lambda v: f"When a rival play breaks away for more than {_yd(v['yards'])}, the runner is "
                  f"caught after {_yd(v['yards'])} (at your 1 if the goal line is closer). "
                  "Once per half.",
    ),
}

_LIMIT_LABELS = {
    FootballPerkLimit.DRIVE: "1/DRIVE",
    FootballPerkLimit.HALF: "1/HALF",
    FootballPerkLimit.GAME: "1/GAME",
}
# Short tags for always-on perks whose trigger fits in a few words.
_TAGS = {
    K.CLOSER: lambda v: f"LAST {_clock(v['window_seconds'])}",
    K.WAKES_UP_LATE: lambda v: "2ND HALF",
    K.MOMENTUM: lambda v: f"UP TO +{_n(v['cap'])}",
    K.HOT_HAND: lambda v: f"+{_n(v['power'])} PER TD",
    K.GROWS_EACH_WEEK: lambda v: f"+{_n(v['power'])} PER GAME",
    K.DECOY: lambda v: "WR PLAYS",
    K.FRESH_LEGS: lambda v: f"{_n(v['bars'])}+ BARS",
    K.INSPIRE: lambda v: f"{_n(v['bars'])}+ BARS",
    K.SIDELINE_HELP: lambda v: "SIDELINE",
}


def perk_card_line(perk: FootballPlayerPerk) -> str:
    """One card-width line (at most 60 characters)."""
    return _WORDING[perk.kind][0](perk.values)


def perk_rules(perk: FootballPlayerPerk) -> str:
    """The complete trigger, effect, and limit in plain sentences."""
    return _WORDING[perk.kind][1](perk.values)


def limit_label(perk: FootballPlayerPerk) -> str | None:
    """'1/DRIVE', '1/HALF', or '1/GAME' for limited perks, or a short tag
    ('LAST 2:00', '3+ BARS') for the always-on perks that have one."""
    tag = _TAGS.get(perk.kind)
    if tag is not None:
        return tag(perk.values)
    return _LIMIT_LABELS.get(perk.limit)


def momentum_bonus_text(bonus: float) -> str:
    """Momentum's current bonus during a game: '+3' (or '+0')."""
    return f"+{_n(bonus)}"


def activation_result(activation: FootballPerkActivation) -> str:
    """Short upper-case effect for an outcome-strip callout."""
    perk = player_perk(activation.kind)
    value = activation.value
    kind = activation.kind
    power_kinds = {
        K.POCKET_PRESENCE: "QB", K.MOTION_JUMP: "WR", K.PULL_LEAD: "OL", K.EDGE_SET: "DL",
        K.NICKEL_LOCK: "CB", K.DOWNHILL_FILL: "S",
    }
    if kind is K.CAPTAINS_ADJUSTMENT and activation.applied:
        return f"LB +{_n(perk.value('power'))} POWER"
    if kind in power_kinds:
        return f"{power_kinds[kind]} +{_n(perk.value('power'))} POWER"
    if kind is K.SCREEN_WALL:
        return (f"RIVAL DL {MINUS}{_n(perk.value('power'))}" if activation.applied
                else f"RIVAL DL {MINUS}{_n(perk.value('power'))} THIS DRIVE")
    if kind is K.CAPTAINS_ADJUSTMENT:
        return f"LB +{_n(perk.value('power'))} REST OF DRIVE"
    if kind in (K.CLOSER, K.WAKES_UP_LATE, K.MOMENTUM, K.HOT_HAND):
        owner = "RB" if kind is K.MOMENTUM else "QB"
        sign = MINUS if value < 0 else "+"
        return f"{owner} {sign}{_n(abs(value))} POWER"
    if kind is K.FRESH_LEGS:
        return f"DL +{_n(value)} POWER"
    if kind is K.DECOY:
        return f"TEAMMATE +{_n(value)} POWER"
    if kind in (K.INSPIRE, K.SIDELINE_HELP):
        return f"{'OTHERS' if kind is K.INSPIRE else 'DEFENDERS'} +{_n(value)} POWER"
    text = {
        K.OPTION_LEDGER: lambda: f"DREW {_n(value)}",
        K.HURRY_UP_CAPTAIN: lambda: f"CLOCK {_n(value)}s",
        K.CHECKDOWN: lambda: f"+{_n(value)} YDS",
        K.ORBIT_BREAKAWAY: lambda: f"+{_n(value)} YDS",
        K.OUTLET_REPEAT: lambda: "CARD KEPT",
        K.DOWNHILL: lambda: f"+{_n(value)} YDS",
        K.FALL_FORWARD: lambda: "+1 YARD FLOOR",
        K.CONTESTED_CATCH: lambda: "REROLL: CAUGHT" if value > 0 else "REROLL: NO CATCH",
        K.MOVE_THE_STICKS: lambda: "FIRST DOWN",
        K.PYLON_REACH: lambda: "TD",
        K.RELEASE_READ: lambda: "RIVAL SCHEME SWAPPED",
        K.PASS_PRO: lambda: "INT ERASED",
        K.TEMPO_READ: lambda: f"DREW {_n(value)}",
        K.FOUR_MINUTE_DRILL: lambda: f"+{_n(value)}s CLOCK",
        K.BREATHING_ROOM: lambda: f"+{_n(value)} YDS FIELD",
        K.CONTAIN: lambda: f"CAPPED AT {_n(perk.value('cap'))}",
        K.COLLAPSE: lambda: "RIVAL PLAY SWAPPED",
        K.KICK_RUSH: lambda: "BLOCKED",
        K.STUNT_SACK: lambda: f"SACK {MINUS}{_n(perk.value('yards'))}",
        K.FIT_AND_SHED: lambda: "DREW A SCHEME",
        K.HOLD_THE_LINE: lambda: "STOPPED SHORT",
        K.READ_KEYS: lambda: "RIVAL HAND READ",
        K.SHORT_FIELD: lambda: f"+{_n(value)} YDS FIELD",
        K.GROWS_EACH_WEEK: lambda: f"+{_n(perk.value('power'))} POWER",
        K.KEEP_IT_INBOUNDS: lambda: f"+{_n(value)}s CLOCK",
        K.BRACKET: lambda: "RIVAL DISCARDS",
        K.DEEP_LOCK: lambda: f"CAPPED AT {_n(perk.value('cap'))}",
        K.LAST_LINE: lambda: "STOPPED AT THE 1",
        K.SAFETY_BLITZ: lambda: f"+{_pct(perk.value('incompletion'))} INC",
        K.TIP_DRILL: lambda: "INT",
        K.SUDDEN_CHANGE: lambda: f"DREW {_n(value or 1)}",
        K.RANGE_DENIAL: lambda: f"+{_n(perk.value('yards'))} YD KICK",
        K.SHORT_MEMORY: lambda: "TURNOVER ERASED",
        K.SECOND_GEAR: lambda: "BREAKAWAY",
        K.SPECTACULAR_GRAB: lambda: "CAUGHT: FIRST DOWN",
        K.PUSH_THE_PILE: lambda: "PUSHED TO THE LINE",
        K.WRECKING_BALL: lambda: "TACKLE FOR LOSS",
        K.FILM_STUDY: lambda: "STOPPED",
        K.HOUSE_CALL: lambda: "PICK-SIX",
        K.ANGLE_TACKLE: lambda: f"CAUGHT AFTER {_n(perk.value('yards'))}",
    }[kind]()
    return text


def activation_player_name(activation: FootballPerkActivation) -> str:
    return PLAYER_TYPES_BY_PERK[activation.kind].name


def activation_callout(activation: FootballPerkActivation) -> str:
    """'PYLON REACH · Boundary Route · TD'."""
    perk = player_perk(activation.kind)
    return f"{perk.name.upper()} · {activation_player_name(activation)} · {activation_result(activation)}"


def activation_log_text(activation: FootballPerkActivation) -> str:
    """A compact Play Log entry: 'Pylon Reach (TD)'."""
    perk = player_perk(activation.kind)
    return f"{perk.name} ({activation_result(activation).lower()})"


def activation_preview_note(activation: FootballPerkActivation) -> str:
    """A short preview note for an estimate perk, e.g. '+10 OL Pull Lead'."""
    perk = player_perk(activation.kind)
    kind = activation.kind
    name = perk.name
    power = {
        K.POCKET_PRESENCE: "QB", K.MOTION_JUMP: "WR", K.PULL_LEAD: "OL", K.EDGE_SET: "DL",
        K.CAPTAINS_ADJUSTMENT: "LB", K.NICKEL_LOCK: "CB", K.DOWNHILL_FILL: "S",
    }
    if kind in power:
        sign = "+"
        return f"{sign}{_n(perk.value('power'))} {power[kind]} {name}"
    if kind is K.SCREEN_WALL:
        return f"{MINUS}{_n(perk.value('power'))} DL {name}"
    if kind in (K.CHECKDOWN, K.DOWNHILL):
        return f"+{_n(activation.value)} yd {name}"
    if kind is K.SAFETY_BLITZ:
        return f"+{_pct(perk.value('incompletion'))} inc {name}"
    if kind in (K.CLOSER, K.WAKES_UP_LATE, K.MOMENTUM, K.HOT_HAND):
        sign = MINUS if activation.value < 0 else "+"
        owner = "RB" if kind is K.MOMENTUM else "QB"
        return f"{sign}{_n(abs(activation.value))} {owner} {name}"
    if kind is K.FRESH_LEGS:
        return f"+{_n(activation.value)} DL {name}"
    if kind in (K.DECOY, K.INSPIRE, K.SIDELINE_HELP):
        return f"+{_n(activation.value)} {name}"
    if kind is K.FILM_STUDY:
        return f"Stopped {name}"
    return name
