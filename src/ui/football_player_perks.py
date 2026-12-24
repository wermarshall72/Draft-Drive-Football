"""The one place for player-perk wording.

``perk_sentence`` is the plain sentence (5 to 10 words) every screen uses. ``perk_rules``
adds the exact numbers, limits, and caps, built from the perk's own ``values``; only the
Collection shows them. The rest describes one ``FootballPerkActivation`` (a badge or a Play
Log entry).
"""

from __future__ import annotations

from src.engine.football import FootballMatchState, FootballPerkActivation
from src.engine.football_enums import FootballPlayerPerkKind as K, FootballPosition, FootballTeamSide
from src.engine.football_perk_context import YARD_PERKS, perk_history
from src.engine.football_player_catalog import PLAYER_PERKS, POSITION_CODES, FootballPlayerPerk
from src.engine.football_roster import FootballPlayer

MINUS = "−"
POSITION_SHORT = POSITION_CODES
# The main rule, said once wherever perks are explained.
LEAD_RULE = "A perk works only on cards that player leads."


def _n(value: float) -> str:
    return f"{value:g}"


def _yd(value: float) -> str:
    return f"{_n(value)} {'yard' if value == 1 else 'yards'}"


def _pct(value: float) -> str:
    return f"{round(value * 100, 4):g}%"


def _cards(value: float) -> str:
    return "a card" if value == 1 else f"{_n(value)} cards"


# kind -> (the plain sentence, the exact rules from the perk's values).
_WORDING = {
    K.BULLDOZER: (
        "Runs they lead gain more yards.",
        lambda v: f"Inside and Outside Runs gain {_yd(v['yards'])} more.",
    ),
    K.SKY_HIGH: (
        "Passes they lead gain more yards.",
        lambda v: f"Completed Short and Deep Passes gain {_yd(v['yards'])} more.",
    ),
    K.BROKEN_RECORD: (
        "Gains more yards when you repeat the last play.",
        lambda v: f"Gains {_yd(v['yards'])} more for each time in a row you just ran the same play this "
                  f"drive, up to {_yd(v['cap'])}. It counts whoever led it.",
    ),
    K.WILD_CARD: (
        "Gains more for each different play this drive.",
        lambda v: f"Gains {_yd(v['yards'])} more for each different play you already ran this drive, "
                  f"up to {_yd(v['cap'])}. It counts whoever led it.",
    ),
    K.SPARK_PLUG: (
        "First downs they lead draw you a card.",
        lambda v: f"A first down draws you {_cards(v['cards'])}. Touchdowns don't count.",
    ),
    K.MONEYBAGS: (
        "Gains more the more unspent AP you have.",
        lambda v: f"Gains {_yd(v['yards'])} more for every {_n(v['step'])} AP you left unspent before the "
                  f"game, up to {_yd(v['cap'])}.",
    ),
    K.CLOCK_KILLER: (
        "Uses more clock while you are ahead.",
        lambda v: f"Uses {_n(v['seconds'])} more seconds while you are ahead. Not on incomplete passes, "
                  "or in overtime.",
    ),
    K.CLUTCH: (
        "Gains more yards on 4th down.",
        lambda v: f"Gains {_yd(v['yards'])} more on 4th down.",
    ),
    K.IRON_MAN: (
        "They never get tired, however often they lead.",
        lambda v: "Leading a play never costs this player energy.",
    ),
    K.HOME_RUN: (
        "Big plays are more likely when they lead.",
        lambda v: f"A big play is {_pct(v['chance'])} more likely, on every play.",
    ),
    K.BRICK_WALL: (
        "Rival runs gain fewer yards.",
        lambda v: f"Rival Inside and Outside Runs gain {_yd(v['yards'])} less.",
    ),
    K.NO_FLY: (
        "Rival passes gain fewer yards.",
        lambda v: f"Rival Short and Deep Passes gain {_yd(v['yards'])} less when caught.",
    ),
    K.STUBBORN: (
        "Stronger if you stop the same play as last drive.",
        lambda v: f"Rival plays gain {_yd(v['yards'])} less if this call stops the same play as your last "
                  "defensive drive's. Nothing on your first drive of a game.",
    ),
    K.SHAPESHIFTER: (
        "Stronger if you stop a different play than last drive.",
        lambda v: f"Rival plays gain {_yd(v['yards'])} less if this call stops a different play than your "
                  "last defensive drive's. Nothing on your first drive of a game.",
    ),
    K.PICKPOCKET: (
        "A 3rd-down stop makes the rival discard a card.",
        lambda v: f"When a 3rd down falls short, the rival discards {_cards(v['cards'])} at random. A new "
                  "card doesn't replace it.",
    ),
    K.BOUNTY_HUNTER: (
        "A takeaway earns you AP after the game.",
        lambda v: f"Each interception, fumble, or 4th-down stop earns {_n(v['ap'])} AP, up to "
                  f"{_n(v['cap'])} a game, paid after the game.",
    ),
    K.CLOSER: (
        "Rival plays gain less while you are ahead.",
        lambda v: f"Rival plays gain {_yd(v['yards'])} less while you are ahead.",
    ),
    K.LAST_STAND: (
        "Rival plays gain less inside your own 20.",
        lambda v: f"Rival plays that start inside your own {_n(v['zone'])} gain {_yd(v['yards'])} less.",
    ),
    K.BRUISER: (
        "Rival players get tired faster.",
        lambda v: f"The rival player leading each play loses {_n(v['bars'])} more energy bar.",
    ),
    K.BALL_HAWK: (
        "Interceptions and fumbles are more likely.",
        lambda v: f"Interceptions and fumbles are {_pct(v['chance'])} more likely, on every play.",
    ),
}


def perk_sentence(perk: FootballPlayerPerk) -> str:
    """The perk in one plain sentence, the same on every screen."""
    return _WORDING[perk.kind][0]


def perk_side_rule(perk: FootballPlayerPerk) -> str:
    return ("Works only on plays this player leads." if perk.offense
            else "Works only on drives whose defense call this player leads.")


def perk_rules(perk: FootballPlayerPerk) -> str:
    """The exact numbers, limits, and caps (the Collection only)."""
    return f"{_WORDING[perk.kind][1](perk.values)} {perk_side_rule(perk)} Not on two-point tries."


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
        K.BRUISER: f"RIVAL {MINUS}{_n(value)} BAR",
        K.BALL_HAWK: "TAKEAWAY",
    }[kind]


def activation_log_text(activation: FootballPerkActivation) -> str:
    """A compact Play Log entry: 'Clutch (+6 yds)', 'Bounty Hunter (+3 AP)'."""
    result = activation_result(activation)
    text = result if result.endswith("AP") else result.lower()
    return f"{PLAYER_PERKS[activation.kind].name} ({text})"
