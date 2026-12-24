"""The shop catalogs: TEAM (player upgrades, Transfers, coaches, Sponsors, Bye Week) and
PLAYBOOK (plays, defense calls, bonus cards, services, Payday cards)."""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType
from typing import Any

from src.engine.football_decks import (
    BONUS_CARD_CATALOG,
    DEFENSIVE_SCHEME_CATALOG,
    OFFENSIVE_PLAY_CATALOG,
)
from src.engine.football_enums import (
    FootballBonusCardAction,
    FootballCardEffect,
    FootballCardUpgrade,
    FootballCardFamily,
    FootballCoachUpgradeEffect,
    FootballCoachUpgradeKind,
    FootballPosition,
    FootballTransferTier,
)
from src.engine.football_player_catalog import (
    OFFENSIVE_POSITIONS,
    TRANSFER_BASE_STATS,
    TRANSFER_PERKS,
    is_transfer_roll,
)
from src.engine.football_roster import MAX_BIG_PLAY, FootballPlayer, FootballRoster
from src.engine.football_card_upgrades import CARD_UPGRADE_NAMES, CARD_UPGRADE_POWER
from src.engine.football_rules import (
    HAND_COUNT_START,
    MAIN_LEAD_MIN_CARDS,
    MAX_ALLOWED_FIRST_DOWN_YARDS,
    MAX_CALL_STREAK_YARDS,
    MAX_CALL_VARIETY_YARDS,
    MAX_HAND_COUNT_YARDS,
    MAX_RUN_STREAK_YARDS,
)
from src.engine.football_shop_models import (
    UPGRADE_STAT_NAMES,
    BYE_WEEK_COST,
    CARD_REMOVAL_COST,
    CARD_UPGRADE_COSTS,
    PAYDAY_CARDS_PER_AP,
    PAYDAY_COST,
    SPONSOR_AP,
    SPONSOR_COST,
    FootballPayday,
    FootballShopCard,
    FootballShopRarity,
    FootballShopSection,
    FootballTransfer,
    FootballUpgrade,
    FootballUpgradeDuration,
    FootballUpgradeStat,
    apply_player_upgrade,
    player_upgrade_effect_text,
)
from src.engine.save_data import UnsupportedSave


# Plan steps 22D and 22E: the special cards' rarities by effect; the plain cards are Common.
CARD_EFFECT_RARITIES = MappingProxyType({
    FootballCardEffect.LATER_DOWNS: FootballShopRarity.UNCOMMON,
    FootballCardEffect.RED_ZONE: FootballShopRarity.UNCOMMON,
    FootballCardEffect.STRONG_EARLY: FootballShopRarity.UNCOMMON,
    FootballCardEffect.THIRD_DOWN: FootballShopRarity.UNCOMMON,
    FootballCardEffect.TWO_MINUTE: FootballShopRarity.RARE,
    FootballCardEffect.COMEBACK: FootballShopRarity.RARE,
    # Plan step 22E.
    FootballCardEffect.PUNISHES_REPEATS: FootballShopRarity.UNCOMMON,
    FootballCardEffect.GROWS: FootballShopRarity.RARE,
    FootballCardEffect.STAYS_UP: FootballShopRarity.RARE,
    FootballCardEffect.FIRST_DOWNS: FootballShopRarity.RARE,
    FootballCardEffect.TIRES: FootballShopRarity.VERY_RARE,
    # Plan step 29, part 2.
    FootballCardEffect.NEW_PLAY: FootballShopRarity.UNCOMMON,
    FootballCardEffect.SAME_LEAD: FootballShopRarity.UNCOMMON,
    FootballCardEffect.COPIES: FootballShopRarity.RARE,
    FootballCardEffect.DRAWS: FootballShopRarity.RARE,
    FootballCardEffect.SAME_CALL: FootballShopRarity.UNCOMMON,
    FootballCardEffect.NEW_CALL: FootballShopRarity.UNCOMMON,
    FootballCardEffect.GOAL_LINE: FootballShopRarity.UNCOMMON,
    FootballCardEffect.BALL_HUNTER: FootballShopRarity.RARE,
})


def _play_scheme_catalog() -> tuple[FootballShopCard, ...]:
    cards: list[FootballShopCard] = []
    for kind, definitions in (
        ("play", OFFENSIVE_PLAY_CATALOG),
        ("scheme", DEFENSIVE_SCHEME_CATALOG),
    ):
        for definition in definitions.values():
            cards.append(
                FootballShopCard(
                    card_id=f"{kind}:{definition.card_id}",
                    name=definition.name,
                    description=definition.description,
                    section=FootballShopSection.PLAYBOOK,
                    rarity=CARD_EFFECT_RARITIES.get(definition.effect, FootballShopRarity.COMMON),
                    cost=2,
                    eligible=lambda _roster: True,
                    effect=lambda roster: roster,
                    football_card=definition,
                )
            )
    rarity_by_action = {
        FootballBonusCardAction.OFFENSIVE_DRAW: FootballShopRarity.UNCOMMON,
        FootballBonusCardAction.DEFENSIVE_DRAW: FootballShopRarity.UNCOMMON,
        FootballBonusCardAction.OPPONENT_DISCARD: FootballShopRarity.RARE,
        FootballBonusCardAction.OFFENSIVE_DRAW_DISCARD: FootballShopRarity.VERY_RARE,
        FootballBonusCardAction.DEFENSIVE_DRAW_DISCARD: FootballShopRarity.VERY_RARE,
        FootballBonusCardAction.CHALLENGE: FootballShopRarity.VERY_RARE,
        FootballBonusCardAction.BREATHER: FootballShopRarity.UNCOMMON,
        FootballBonusCardAction.WATER_BREAK: FootballShopRarity.RARE,
        FootballBonusCardAction.SECOND_WIND: FootballShopRarity.VERY_RARE,
    }
    for definition in BONUS_CARD_CATALOG.values():
        cards.append(
            FootballShopCard(
                card_id=f"bonus:{definition.card_id}",
                name=definition.name,
                description=definition.description,
                section=FootballShopSection.PLAYBOOK,
                rarity=rarity_by_action[definition.action],
                cost=2,
                eligible=lambda _roster: True,
                effect=lambda roster: roster,
                bonus_card=definition,
            )
        )
    cards.append(
        FootballShopCard(
            card_id="remove-one-card",
            name="Remove One Card",
            description=(
                "Rare shop-only service: choose one owned card to remove "
                "permanently. Costs 2 AP."
            ),
            section=FootballShopSection.PLAYBOOK,
            rarity=FootballShopRarity.RARE,
            cost=CARD_REMOVAL_COST,
            eligible=lambda _roster: True,
            effect=lambda roster: roster,
            is_removal=True,
        )
    )
    for upgrade, card_id, rarity, description in (
        (FootballCardUpgrade.POWER, "power-upgrade", FootballShopRarity.RARE,
         "Rare shop-only service: choose one owned play or defense call. Whenever "
         "that copy is played or is your call in force, its lead gets "
         f"+{CARD_UPGRADE_POWER:g} power. Once per copy. Costs "
         f"{CARD_UPGRADE_COSTS[FootballCardUpgrade.POWER]} AP."),
        (FootballCardUpgrade.NO_TIRE, "no-tire-upgrade", FootballShopRarity.VERY_RARE,
         "Very Rare shop-only service: choose one owned play or defense call. Its "
         "lead loses no energy bars when that copy is played, or while it is your "
         "call in force. Once per copy. Costs "
         f"{CARD_UPGRADE_COSTS[FootballCardUpgrade.NO_TIRE]} AP."),
    ):
        cards.append(
            FootballShopCard(
                card_id=card_id,
                name=CARD_UPGRADE_NAMES[upgrade],
                description=description,
                section=FootballShopSection.PLAYBOOK,
                rarity=rarity,
                cost=CARD_UPGRADE_COSTS[upgrade],
                eligible=lambda _roster: True,
                effect=lambda roster: roster,
                card_upgrade=upgrade,
            )
        )
    for payday, name, matching in (
        (FootballPayday.RUN, "Run Payday", "run plays"),
        (FootballPayday.PASS, "Pass Payday", "pass plays"),
        (FootballPayday.RUN_STOP, "Run Stop Payday", "defense calls that stop a run"),
        (FootballPayday.PASS_STOP, "Pass Stop Payday", "defense calls that stop a pass"),
    ):
        cards.append(
            FootballShopCard(
                card_id=f"payday:{payday.value}",
                name=name,
                description=(
                    f"Pays 1 AP right away for every {PAYDAY_CARDS_PER_AP} {matching} you own, "
                    "rounded down. Every copy counts, special versions too; bonus and "
                    "energy cards don't. It never joins your playbook."
                ),
                section=FootballShopSection.PLAYBOOK,
                rarity=FootballShopRarity.UNCOMMON,
                cost=PAYDAY_COST,
                eligible=lambda _roster: True,
                effect=lambda roster: roster,
                payday=payday,
            )
        )
    return tuple(cards)


def _playbook_card_rarities() -> Mapping[str, FootballShopRarity]:
    rarities: dict[str, FootballShopRarity] = {}
    for card in _play_scheme_catalog():
        if card.football_card is not None:
            card_id = card.football_card.card_id
        elif card.bonus_card is not None:
            card_id = card.bonus_card.card_id
        else:
            continue
        rarities[card_id] = card.rarity
    return MappingProxyType(rarities)


PLAYBOOK_CARD_RARITIES = _playbook_card_rarities()


# What a permanent Big Play upgrade adds, Common to Very Rare; a next-game one adds twice
# that. On offense a point of Big Play is worth about two thirds of a point of power, so the
# same price buys more of it (docs/big-play-balance.md).
OFFENSE_BIG_PLAY_UPGRADES = (0.02, 0.03, 0.05, 0.06)
DEFENSE_BIG_PLAY_UPGRADES = (0.01, 0.02, 0.03, 0.04)


def _player_upgrade_catalog() -> tuple[FootballShopCard, ...]:
    cards: list[FootballShopCard] = []
    position_names = {
        FootballPosition.QB: "QB",
        FootballPosition.RB: "RB",
        FootballPosition.WR: "WR",
        FootballPosition.O_LINE: "O-line",
        FootballPosition.D_LINE: "D-line",
        FootballPosition.LINEBACKERS: "Linebacker",
        FootballPosition.CORNERBACKS: "Cornerback",
        FootballPosition.SAFETIES: "Safety",
    }
    for position in FootballPosition:
        for stat in FootballUpgradeStat:
            for rank, rarity in enumerate(FootballShopRarity, start=1):
                for duration in FootballUpgradeDuration:
                    factor = 2 if duration is FootballUpgradeDuration.TEMPORARY else 1
                    amount = factor * {
                        FootballUpgradeStat.POWER: rank,
                        FootballUpgradeStat.STAMINA: 0.05 * rank,
                        FootballUpgradeStat.BIG_PLAY: (
                            OFFENSE_BIG_PLAY_UPGRADES if position in OFFENSIVE_POSITIONS
                            else DEFENSE_BIG_PLAY_UPGRADES)[rank - 1],
                    }[stat]
                    amount = round(amount, 4)
                    rarity_name = rarity.value.replace("_", " ").title()
                    duration_name = duration.value.title()
                    position_name = position_names[position]
                    effect = player_upgrade_effect_text(stat, amount)
                    cost = 2 if duration is FootballUpgradeDuration.TEMPORARY else 3
                    lifetime = ("for the next completed match" if factor == 2
                                else "for the rest of the run")
                    bound = {
                        FootballUpgradeStat.POWER: "",
                        FootballUpgradeStat.STAMINA: " Stamina is capped at 100%.",
                        FootballUpgradeStat.BIG_PLAY: f" Big Play is capped at {MAX_BIG_PLAY:.0%}.",
                    }[stat]
                    upgrade = FootballUpgrade(
                        upgrade_id=f"{position.value.lower()}_{stat.value}_{rarity.value}_{duration.value}",
                        name=f"{duration_name} {rarity_name} {position_name} {UPGRADE_STAT_NAMES[stat]} Upgrade",
                        description=f"{position_name}: {effect} {lifetime}.{bound} {cost} AP.",
                        position=position,
                        stat=stat,
                        amount=amount,
                        cost=cost,
                        rarity=rarity,
                        duration=duration,
                    )
                    cards.append(_player_upgrade_card(upgrade))
    return tuple(cards)


_TRANSFER_POSITION_NAMES = {
    FootballPosition.QB: "QB",
    FootballPosition.RB: "RB",
    FootballPosition.WR: "WR",
    FootballPosition.O_LINE: "O-line",
    FootballPosition.D_LINE: "D-line",
    FootballPosition.LINEBACKERS: "Linebacker",
    FootballPosition.CORNERBACKS: "Cornerback",
    FootballPosition.SAFETIES: "Safety",
}


def _transfer_card(transfer: FootballTransfer) -> FootballShopCard:
    position, tier = transfer.position, transfer.tier
    tier_name = "Rare" if tier is FootballTransferTier.RARE else "Very Rare"
    power, big_play, stamina = TRANSFER_BASE_STATS[tier]
    position_name = _TRANSFER_POSITION_NAMES[position]
    perks = "one random perk" if TRANSFER_PERKS[tier] == 1 else "two different random perks"
    return FootballShopCard(
        card_id=transfer.card_id,
        name=f"{tier_name} {position_name} Transfer",
        description=(
            f"A new {position_name} with {perks} joins for the rest of the run (about "
            f"{power} Power, {big_play}% Big Play, {stamina}% Stamina, higher in one and lower "
            f"in another). The current "
            f"{position_name} leaves with every upgrade bought for that player. One Transfer "
            f"per position. {transfer.cost} AP."
        ),
        section=FootballShopSection.TEAM,
        rarity=(
            FootballShopRarity.RARE if tier is FootballTransferTier.RARE
            else FootballShopRarity.VERY_RARE
        ),
        cost=transfer.cost,
        eligible=lambda roster: roster.players[position].transfer is None,
        effect=_transfer_needs_player,
        transfer=transfer,
    )


def _transfer_needs_player(roster: FootballRoster) -> FootballRoster:
    raise ValueError("A Transfer is signed through FootballShop.buy_card with its rolled player.")


def _transfer_catalog() -> tuple[FootballShopCard, ...]:
    """A Rare and a Very Rare Transfer for each position."""
    return tuple(
        _transfer_card(FootballTransfer(position, tier))
        for position in FootballPosition for tier in FootballTransferTier
    )


def _transfer_offers_from_save_data(
    data: Mapping[str, Any], offers: list[FootballShopCard | None]
) -> dict[str, FootballPlayer]:
    """Every visible Transfer offer has exactly one possible player, and nothing else."""
    transfers = {
        card.card_id: card.transfer for card in offers
        if card is not None and card.transfer is not None
    }
    if set(data) != set(transfers):
        raise UnsupportedSave("Transfer players must match the visible Transfer offers.")
    players: dict[str, FootballPlayer] = {}
    for card_id, item in data.items():
        player = FootballPlayer.from_save_data(item)
        if not is_transfer_roll(player, transfers[card_id].position, transfers[card_id].tier):
            raise UnsupportedSave(f"Transfer offer {card_id!r} has an impossible player.")
        players[card_id] = player
    return players


def _player_upgrade_card(
    upgrade: FootballUpgrade,
) -> FootballShopCard:
    return FootballShopCard(
        card_id=upgrade.upgrade_id,
        name=upgrade.name,
        description=upgrade.description,
        section=FootballShopSection.TEAM,
        rarity=upgrade.rarity,
        cost=upgrade.cost,
        eligible=lambda _roster: True,
        effect=lambda roster: apply_player_upgrade(roster, upgrade),
        upgrade=upgrade,
    )


def _coach_upgrade_card(
    upgrade_id: str,
    name: str,
    description: str,
    kind: FootballCoachUpgradeKind,
    magnitude: float,
    rarity: FootballShopRarity,
    cost: int,
    *,
    family: FootballCardFamily | None = None,
) -> FootballShopCard:
    effect = FootballCoachUpgradeEffect(
        upgrade_id=upgrade_id,
        kind=kind,
        magnitude=magnitude,
        family=family,
    )
    return FootballShopCard(
        card_id=upgrade_id,
        name=name,
        description=description,
        section=FootballShopSection.TEAM,
        rarity=rarity,
        cost=cost,
        eligible=lambda _roster: True,
        effect=lambda roster: roster,
        coach_upgrade_effect=effect,
    )


def _coach_upgrade_catalog() -> tuple[FootballShopCard, ...]:
    common = FootballShopRarity.COMMON
    uncommon = FootballShopRarity.UNCOMMON
    rare = FootballShopRarity.RARE
    return (
        _coach_upgrade_card(
            "two_minute_drill",
            "Two-Minute Drill",
            "Your QB, RB, WR, and O-line gain +5% power when they contribute. "
            "Relative bonuses stack additively, up to +20%.",
            FootballCoachUpgradeKind.OFFENSE_POWER_BOOST,
            0.05,
            common,
            3,
        ),
        _coach_upgrade_card(
            "front_seven_film",
            "Front Seven Film",
            "Your D-line, linebackers, cornerbacks, and safeties gain +5% power "
            "when they contribute. Relative bonuses stack additively, up to +20%.",
            FootballCoachUpgradeKind.DEFENSE_POWER_BOOST,
            0.05,
            common,
            3,
        ),
        _coach_upgrade_card(
            "fourth_quarter_conditioning",
            "Fourth-Quarter Conditioning",
            "Your offensive players lose less power when tired: +0.10 effective stamina for each "
            "offensive player. Bonuses stack to +0.30; each player's total is "
            "capped at 1.00.",
            FootballCoachUpgradeKind.OFFENSE_STAMINA_BOOST,
            0.10,
            common,
            3,
        ),
        _coach_upgrade_card(
            "iron_lungs",
            "Iron Lungs",
            "Your defensive players lose less power when tired: +0.10 effective stamina for each "
            "defensive player. Bonuses stack to +0.30; each player's total is "
            "capped at 1.00.",
            FootballCoachUpgradeKind.DEFENSE_STAMINA_BOOST,
            0.10,
            common,
            3,
        ),
        _coach_upgrade_card(
            "tempo_install",
            "Tempo Install",
            "Normal offensive card plays use 10% less clock, relative to the "
            "printed duration. Changes stack and clamp to 75%-125%; round "
            "half-up to whole seconds, minimum 1. Incomplete passes still use "
            "5 seconds; conversions and special teams keep their timing.",
            FootballCoachUpgradeKind.OFFENSIVE_PLAY_CLOCK_DELTA,
            -0.10,
            uncommon,
            3,
        ),
        _coach_upgrade_card(
            "vertical_threat",
            "Vertical Threat",
            "Deep Pass result-calculation yards improve by 10% after "
            "additive perks and before the -5 to 25 yard cap. Negative gains "
            "become 10% less negative; zero stays zero. Opposing effects "
            "combine additively before the direction is applied. Incomplete "
            "passes and interceptions remain zero; play risks and breakaway gains are unchanged.",
            FootballCoachUpgradeKind.OFFENSIVE_FAMILY_YARDAGE_DELTA,
            0.10,
            uncommon,
            3,
            family=FootballCardFamily.DEEP_PASS,
        ),
        _coach_upgrade_card(
            "ball_security_clinic",
            "Ball-Security Clinic",
            "Reduce your offense's conditional interception chance by 20% "
            "relative after matchup and coach adjustments; fumble risk is "
            "unchanged.",
            FootballCoachUpgradeKind.INTERCEPTION_RISK_REDUCTION,
            0.20,
            uncommon,
            3,
        ),
        # Plan step 22F.
        _coach_upgrade_card(
            "halftime_adjustments",
            "Halftime Adjustments",
            "If your team trails when the 1st half ends, all 8 of your players get +5 "
            "power for the whole 2nd half and any overtime. It is a flat bonus like a "
            "perk's, added before energy. It is set at halftime and stays on even if "
            "you take the lead.",
            FootballCoachUpgradeKind.HALFTIME_TRAILING_POWER,
            5,
            uncommon,
            3,
        ),
        _coach_upgrade_card(
            "go_for_it_coach",
            "Go-For-It Coach",
            "When your offense runs a play on 4th down, it gains +2 yards (added with "
            "the perks' yards, before the -5 to 25 yard cap), and its lead loses "
            "no energy bars that snap. Punts, field goals, and tries are not plays.",
            FootballCoachUpgradeKind.FOURTH_DOWN_PLAY,
            2,
            common,
            3,
        ),
        _coach_upgrade_card(
            "next_man_up",
            "Next Man Up",
            "Your offensive players never drop below 75% of their power from "
            "tiredness, however many bars they have lost. With a stamina upgrade, "
            "each player keeps whichever is higher.",
            FootballCoachUpgradeKind.OFFENSE_POWER_FLOOR,
            0.75,
            rare,
            4,
        ),
        _coach_upgrade_card(
            "deep_rotation",
            "Deep Rotation",
            "Your defensive players never drop below 75% of their power from "
            "tiredness, however many bars they have lost. With a stamina upgrade, "
            "each player keeps whichever is higher.",
            FootballCoachUpgradeKind.DEFENSE_POWER_FLOOR,
            0.75,
            rare,
            4,
        ),
        _coach_upgrade_card(
            "multiple_looks",
            "Multiple Looks",
            "Each of your plays gains +1 yard for every different play your "
            "offense has already run this drive, up to +4 (added with the perks' "
            "yards, before the -5 to 25 yard cap). Tries and snaps a Challenge "
            "overturned do not count.",
            FootballCoachUpgradeKind.FAMILY_VARIETY_YARDS,
            1,
            rare,
            4,
        ),
        _coach_upgrade_card(
            "identity_offense",
            "Identity Offense",
            "If your offensive playbook holds 6 or more run plays (Inside Run, Outside "
            "Run), your run plays gain +2 yards. If it holds 6 or more pass "
            "plays (Short Pass, Deep Pass), your pass plays gain +2 yards. Every "
            "owned copy counts; bonus and energy cards do not. Both can be on.",
            FootballCoachUpgradeKind.OFFENSIVE_IDENTITY_YARDS,
            2,
            rare,
            4,
        ),
        _coach_upgrade_card(
            "identity_defense",
            "Identity Defense",
            "If you own 6 or more defense calls that stop a run, rival run "
            "plays gain 2 fewer yards. If you own 6 or more that stop a pass, "
            "rival pass plays gain 2 fewer yards. It works whatever your current "
            "defense call is. Both can be on.",
            FootballCoachUpgradeKind.DEFENSIVE_IDENTITY_YARDS,
            2,
            rare,
            4,
        ),
        # Plan step 22K.
        _coach_upgrade_card(
            "special_teams_coach",
            "Special Teams Coach",
            "Your punt and kickoff returns gain +5 yards (one that doesn't score stops "
            "a yard short of the goal line), your field goals are 5 percentage points "
            "more likely to be good, up to 100%, and your punts and field goals are "
            "blocked 25% less often. Extra points are unchanged.",
            FootballCoachUpgradeKind.SPECIAL_TEAMS,
            5,
            common,
            3,
        ),
        _coach_upgrade_card(
            "balanced_attack",
            "Balanced Attack",
            "A run play right after a pass play, or a pass play right after a run play, "
            "on the same drive gains +2 yards (added with the perks' yards, before the "
            "-5 to 25 yard cap). The first play of a drive gets nothing. Tries and "
            "snaps a Challenge overturned do not count.",
            FootballCoachUpgradeKind.FAMILY_SWITCH_YARDS,
            2,
            uncommon,
            3,
        ),
        _coach_upgrade_card(
            "keep_the_chains",
            "Keep the Chains",
            "Each first down your offense earns on a drive gives the drive's later "
            "plays +1 yard, up to +3 (added with the perks' yards, before the -5 to 25 "
            "yard cap). It starts over every drive. Tries and snaps a Challenge "
            "overturned do not count.",
            FootballCoachUpgradeKind.DRIVE_FIRST_DOWN_YARDS,
            1,
            uncommon,
            3,
        ),
        _coach_upgrade_card(
            "small_playbook",
            "Small Playbook",
            "While your offensive playbook holds 8 or fewer cards, your plays gain +2 "
            "yards (added with the perks' yards, before the -5 to 25 yard cap). Every "
            "owned copy counts, bonus and energy cards too.",
            FootballCoachUpgradeKind.SMALL_PLAYBOOK_YARDS,
            2,
            uncommon,
            3,
        ),
        _coach_upgrade_card(
            "war_chest",
            "War Chest",
            "All 8 of your players get +1 power for every 5 AP you have left when the "
            "match starts, up to +5. It is a flat bonus like a perk's, added before "
            "energy, and stays the same all match. The AP is not spent.",
            FootballCoachUpgradeKind.SAVED_AP_POWER,
            1,
            rare,
            4,
        ),
        _coach_upgrade_card(
            "win_streak",
            "Win Streak",
            "All 8 of your players get +1 power for each win in a row before this "
            "match, up to +5. It is a flat bonus like a perk's, added before energy. A "
            "loss starts it over; a Bye Week neither adds to it nor breaks it. Playoff "
            "wins count.",
            FootballCoachUpgradeKind.WIN_STREAK_POWER,
            1,
            rare,
            4,
        ),
        _coach_upgrade_card(
            "coach_of_the_year",
            "Coach of the Year",
            "All 8 of your players get +2 power for each other coach in your 5 coach "
            "spots when the match starts, up to +8. It is a flat bonus like a perk's, "
            "added before energy.",
            FootballCoachUpgradeKind.OTHER_COACHES_POWER,
            2,
            FootballShopRarity.VERY_RARE,
            6,
        ),
        *_strategy_coaches(),
    )


def half_text(amount: float) -> str:
    """A number of yards with halves as football fans read them: ½, 1½, 5, 0.4."""
    whole, half = divmod(amount, 1)
    return f"{int(whole) or ''}½" if half == 0.5 else f"{amount:g}"


def _strategy_coaches() -> tuple[FootballShopCard, ...]:
    """Plan step 29, part 2: seventeen coaches that each reward a strategy. Magnitudes are
    tuned in docs/shop-build-balance.md; the caps and thresholds are in ``football_rules``."""
    common, uncommon, rare = (
        FootballShopRarity.COMMON, FootballShopRarity.UNCOMMON, FootballShopRarity.RARE)
    kinds = FootballCoachUpgradeKind
    cap = " (added with the perks' yards, before the -5 to 25 yard cap)"
    fresh = " It starts over every drive. Tries and snaps a Challenge overturned do not count."
    stat = f" It works like the stat: up to {MAX_BIG_PLAY:.0%}, and not on tries."

    def yards(amount: float) -> str:
        return f"{half_text(amount)} yard" + ("" if amount in (0.5, 1) else "s")

    def points(chance: float) -> str:
        return f"{chance * 100:g} percentage points"

    def coach(upgrade_id, name, kind, magnitude, rarity, rule) -> FootballShopCard:
        return _coach_upgrade_card(
            upgrade_id, name, rule(magnitude), kind, magnitude, rarity, 4 if rarity is rare else 3)

    return (
        coach("ground_game", "Ground Game", kinds.RUN_STREAK_YARDS, 0.5, common, lambda n: (
            f"A run play gains +{yards(n)} for each run in a row just before it this drive, up "
            f"to +{half_text(MAX_RUN_STREAK_YARDS)}{cap}. Inside and Outside Runs both count.{fresh}")),
        coach("air_show", "Air Show", kinds.AFTER_COMPLETION_YARDS, 2.5, common, lambda n: (
            f"A pass play gains +{yards(n)} when the last play this drive was a completed "
            f"pass{cap}. An incomplete pass or a sack is not a completed pass.{fresh}")),
        coach("open_field", "Open Field", kinds.RUN_BIG_PLAY, 0.15, uncommon, lambda n: (
            f"The lead of each of your run plays has +{n:.0%} Big Play.{stat}")),
        coach("bombs_away", "Bombs Away", kinds.PASS_BIG_PLAY, 0.15, uncommon, lambda n: (
            f"The lead of each of your pass plays has +{n:.0%} Big Play.{stat}")),
        coach("run_it_back", "Run It Back", kinds.REPEAT_PLAY_ENERGY, 1, uncommon, lambda n: (
            "When the last play this drive was the same play, whoever led it, its lead loses "
            f"no energy bars that snap.{fresh}")),
        coach("star_treatment", "Star Treatment", kinds.MAIN_LEAD_POWER, 5, uncommon, lambda n: (
            f"Each offensive player who leads {MAIN_LEAD_MIN_CARDS} or more of the cards you own "
            f"gets +{n:g} power. Special versions count; bonus and energy cards have no lead. It "
            "is a flat bonus like a perk's, added before energy.")),
        coach("card_counter", "Card Counter", kinds.HAND_COUNT_YARDS, 0.5, uncommon, lambda n: (
            f"Your plays gain +{yards(n)} for each card above {HAND_COUNT_START} in your offense "
            f"hand when you choose the play, up to +{half_text(MAX_HAND_COUNT_YARDS)}{cap}. Every card "
            "counts, bonus cards and the play itself too. Not on tries.")),
        coach("run_stuffers", "Run Stuffers", kinds.RIVAL_RUN_LOSS, 0.05, common, lambda n: (
            f"Rival run plays lose yards {points(n)} more often, whatever your defense call. "
            "Not on tries.")),
        coach("pass_blanket", "Pass Blanket", kinds.RIVAL_PASS_INCOMPLETE, 0.06, common, lambda n: (
            f"Rival pass plays fall incomplete {points(n)} more often, whatever your defense "
            "call. Not on tries.")),
        coach("run_blitz", "Run Blitz", kinds.RIVAL_RUN_BIG_PLAY, 0.08, uncommon, lambda n: (
            f"The lead of your defense call has +{n:.0%} Big Play on rival run plays: more lost "
            f"yards and a few more fumbles.{stat}")),
        coach("pass_rush", "Pass Rush", kinds.RIVAL_PASS_BIG_PLAY, 0.08, uncommon, lambda n: (
            f"The lead of your defense call has +{n:.0%} Big Play on rival pass plays: more "
            f"sacks and a few more interceptions.{stat}")),
        coach("film_loop", "Film Loop", kinds.SAME_CALL_STREAK_YARDS, 0.5, uncommon, lambda n: (
            f"Rival plays gain {yards(n)} less for each of your last defensive drives in a row "
            "this game with a call that stops the same play as this one, up to "
            f"{half_text(MAX_CALL_STREAK_YARDS)}{cap}. Who leads doesn't matter. Not on tries.")),
        coach("disguise", "Disguise", kinds.CALL_VARIETY_YARDS, 0.4, uncommon, lambda n: (
            f"Rival plays gain {yards(n)} less for each different play your calls have stopped "
            f"in this game's earlier defensive drives, up to {half_text(MAX_CALL_VARIETY_YARDS)}{cap}. "
            "Not on tries.")),
        coach("takeaway_spark", "Takeaway Spark", kinds.TAKEAWAY_DRIVE_YARDS, 5, uncommon, lambda n: (
            f"Every play of a drive that starts with your interception or fumble recovery gains "
            f"+{yards(n)}{cap}. A stop on 4th down, a blocked kick, or a new half does not "
            "count. Not on tries.")),
        coach("empty_hands", "Empty Hands", kinds.SHORT_HAND_YARDS, 0.5, uncommon, lambda n: (
            f"Rival plays gain {yards(n)} less for each card below {HAND_COUNT_START} in the "
            f"rival's offense hand when they choose the play{cap}. Not on tries.")),
        coach("heavy_legs", "Heavy Legs", kinds.TIRED_LEAD_YARDS, 5, rare, lambda n: (
            f"A rival play gains {yards(n)} less when its lead is tired before the snap (1½ "
            f"energy bars or fewer){cap}. Not on tries.")),
        coach("bend_dont_break", "Bend Don't Break", kinds.ALLOWED_FIRST_DOWN_YARDS, 0.5, rare, lambda n: (
            f"Rival plays gain {yards(n)} less for each first down the rival has made this drive, "
            f"up to {half_text(MAX_ALLOWED_FIRST_DOWN_YARDS)}{cap}.{fresh}")),
    )


def _sponsor_catalog() -> tuple[FootballShopCard, ...]:
    """One card per position; together they are one shop item (``shop_item_key``), and
    the shop's stream picks which position it is offered for."""
    return tuple(
        FootballShopCard(
            card_id=f"sponsor_{position.value.lower()}",
            name=f"{_TRANSFER_POSITION_NAMES[position]} Sponsor",
            description=(
                f"Your {_TRANSFER_POSITION_NAMES[position]} brings +{SPONSOR_AP} AP to every "
                "later shop. One Sponsor per player. Signing a Transfer at the position "
                f"loses it. {SPONSOR_COST} AP."
            ),
            section=FootballShopSection.TEAM,
            rarity=FootballShopRarity.RARE,
            cost=SPONSOR_COST,
            eligible=lambda _roster: True,
            effect=lambda roster: roster,
            sponsor=position,
        )
        for position in FootballPosition
    )


BYE_WEEK_CARD = FootballShopCard(
    card_id="bye_week",
    name="Bye Week",
    description=(
        "Skip this week's game after you finish shopping, with no win or "
        "loss. Keep shopping until then; unspent AP is saved for the next shop. "
        "Available once per run."
    ),
    section=FootballShopSection.TEAM,
    rarity=FootballShopRarity.VERY_RARE,
    cost=BYE_WEEK_COST,
    eligible=lambda _roster: True,
    effect=lambda roster: roster,
    is_bye_week=True,
)


PLAYER_UPGRADE_CATALOG = _player_upgrade_catalog()
TRANSFER_CATALOG = _transfer_catalog()
COACH_UPGRADE_CATALOG = _coach_upgrade_catalog()
SPONSOR_CATALOG = _sponsor_catalog()
TEAM_CATALOG = (
    PLAYER_UPGRADE_CATALOG + TRANSFER_CATALOG + COACH_UPGRADE_CATALOG + SPONSOR_CATALOG
    + (BYE_WEEK_CARD,)
)
