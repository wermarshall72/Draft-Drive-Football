"""Card upgrades (plan step 22G): permanent upgrades bought for one owned copy.

A Power Upgrade gives both of the copy's players ``CARD_UPGRADE_POWER`` flat power
(added with the perks' and card effects' before energy) whenever the copy is the
played play or the defense call in force. A No-Tire Upgrade makes its players lose
no bars when it is played, or (a call) on each rival snap while it is in force;
rest is unchanged. Both belong to the exact copy (its copy id), so two copies of
one card can differ. The rival's call upgrades count only at resolution: blind
estimates (YDS LIVE, every AI offensive choice) never read the call in force.
"""

from __future__ import annotations

from collections.abc import Iterable

from src.engine.football import FootballCardCopy, FootballDeckState, FootballMatchState
from src.engine.football_enums import (
    FootballCardUpgrade,
    FootballTeamSide,
    OffensivePlayAction,
    DefensiveSchemeAction,
)

CARD_UPGRADE_POWER = 3.0
# For the AI only: what a No-Tire copy's saved bars are worth, as flat power for
# each of its two players on the snaps it is played or in force (a first guess;
# step 23 tunes it).
NO_TIRE_POWER_EQUIVALENT = 1.5
CARD_UPGRADE_NAMES = {
    FootballCardUpgrade.POWER: "Power Upgrade",
    FootballCardUpgrade.NO_TIRE: "No-Tire Upgrade",
}


def copy_power_bonus(card: FootballCardCopy | None) -> float:
    """Flat power for each of the copy's players while it is played / in force."""
    if card is not None and FootballCardUpgrade.POWER in card.upgrades:
        return CARD_UPGRADE_POWER
    return 0.0


def copy_no_tire(card: FootballCardCopy | None) -> bool:
    return card is not None and FootballCardUpgrade.NO_TIRE in card.upgrades


def copy_upgrade_power(card: FootballCardCopy | None) -> float:
    """The AI's value of a copy's upgrades, in power for each of its players."""
    return copy_power_bonus(card) + (NO_TIRE_POWER_EQUIVALENT if copy_no_tire(card) else 0.0)


def upgradable(card: FootballCardCopy, upgrade: FootballCardUpgrade) -> bool:
    """A play or defense-call copy (never a bonus or energy card) without ``upgrade``."""
    from src.engine.football_decks import DEFENSIVE_SCHEME_CATALOG, OFFENSIVE_PLAY_CATALOG

    return (
        (card.card_id in OFFENSIVE_PLAY_CATALOG or card.card_id in DEFENSIVE_SCHEME_CATALOG)
        and upgrade not in card.upgrades
    )


def _deck(state: FootballMatchState, side: FootballTeamSide, offensive: bool) -> FootballDeckState | None:
    group = "offense" if offensive else "defense"
    deck = getattr(state, f"{side.value}_{group}_deck")
    return deck if isinstance(deck, FootballDeckState) else None


def owned_copy(
    state: FootballMatchState, side: FootballTeamSide, copy_id: str | None, *, offensive: bool,
) -> FootballCardCopy | None:
    """``side``'s owned copy with ``copy_id`` in the given deck, if any."""
    deck = _deck(state, side, offensive)
    if deck is None or copy_id is None:
        return None
    return next((card for card in deck.owned if card.copy_id == copy_id), None)


def active_call_copy(state: FootballMatchState) -> FootballCardCopy | None:
    """The defense's copy of the call in force (None between drives). Resolution
    and the defense's own reads only: never the offense's blind estimate."""
    if state.current_drive_defensive_scheme is None:
        return None
    from src.engine.football_match_flow import active_scheme_copy_id

    defense = (
        FootballTeamSide.TEAM_B if state.possession is FootballTeamSide.TEAM_A
        else FootballTeamSide.TEAM_A
    )
    return owned_copy(state, defense, active_scheme_copy_id(state), offensive=False)


# id(owned cards) -> (the tuple, its No-Tire copy ids). Owned tuples are immutable
# and shared by every later deck state until a card is added or changed.
_NO_TIRE_IDS: dict[int, tuple[tuple, tuple[str, ...]]] = {}


def _no_tire_in(owned: tuple[FootballCardCopy, ...]) -> tuple[str, ...]:
    hit = _NO_TIRE_IDS.get(id(owned))
    if hit is not None and hit[0] is owned:
        return hit[1]
    found = tuple(card.copy_id for card in owned if copy_no_tire(card))
    if len(_NO_TIRE_IDS) >= 256:
        _NO_TIRE_IDS.clear()
    _NO_TIRE_IDS[id(owned)] = (owned, found)
    return found


def no_tire_copy_ids(state: FootballMatchState) -> frozenset[str]:
    """Every No-Tire copy either team owns (copy ids are unique per owner)."""
    found: set[str] = set()
    for side in FootballTeamSide:
        for offensive in (True, False):
            deck = _deck(state, side, offensive)
            if deck is not None:
                found.update(_no_tire_in(deck.owned))
    return frozenset(found)


def upgrade_rank(card: FootballCardCopy) -> tuple[float, bool]:
    """Sort key for copies of one card: the most upgraded first."""
    return (copy_power_bonus(card), copy_no_tire(card))


def best_copy(
    cards: Iterable[FootballCardCopy],
    action: OffensivePlayAction | DefensiveSchemeAction,
) -> FootballCardCopy | None:
    """The most upgraded copy of ``action`` among ``cards`` (the first on a tie)."""
    from src.engine.football_decks import DEFENSIVE_SCHEME_CATALOG, OFFENSIVE_PLAY_CATALOG

    catalog = OFFENSIVE_PLAY_CATALOG if isinstance(action, OffensivePlayAction) else DEFENSIVE_SCHEME_CATALOG
    best: FootballCardCopy | None = None
    for card in cards:
        definition = catalog.get(card.card_id)
        if definition is None or definition.action is not action:
            continue
        if best is None or upgrade_rank(card) > upgrade_rank(best):
            best = card
    return best
