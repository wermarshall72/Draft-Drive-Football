"""The shop catalogs (plays and schemes, player upgrades, Transfers, coach upgrades) and applying
player upgrades."""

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
    FootballCardFamily,
    FootballCoachUpgradeEffect,
    FootballCoachUpgradeKind,
    FootballPosition,
    FootballTransferTier,
)
from src.engine.football_player_catalog import (
    PLAYER_TYPES_BY_POSITION,
    TRANSFER_BASE_STATS,
    TRANSFER_TYPES_BY_POSITION,
    player_type_for_id,
    transfer_stats_in_range,
)
from src.engine.football_roster import FootballRoster
from src.engine.football_shop_models import (
    CARD_REMOVAL_COST,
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
                    section=FootballShopSection.PLAYS_SCHEMES,
                    rarity=FootballShopRarity.COMMON,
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
                section=FootballShopSection.PLAYS_SCHEMES,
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
            section=FootballShopSection.PLAYS_SCHEMES,
            rarity=FootballShopRarity.RARE,
            cost=CARD_REMOVAL_COST,
            eligible=lambda _roster: True,
            effect=lambda roster: roster,
            is_removal=True,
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
                    amount = rank * factor * {
                        FootballUpgradeStat.POWER: 1,
                        FootballUpgradeStat.STAMINA: 0.05,
                        FootballUpgradeStat.VOLATILITY: 0.01,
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
                        FootballUpgradeStat.VOLATILITY: " Volatility cannot drop below 0%.",
                    }[stat]
                    upgrade = FootballUpgrade(
                        upgrade_id=f"{position.value.lower()}_{stat.value}_{rarity.value}_{duration.value}",
                        name=f"{duration_name} {rarity_name} {position_name} {stat.value.title()} Upgrade",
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
    position = transfer.position
    player_type = player_type_for_id(transfer.type_id)
    assert player_type.perk is not None
    tier_name = "Rare" if transfer.tier is FootballTransferTier.RARE else "Very Rare"
    power, volatility, stamina = TRANSFER_BASE_STATS[position][transfer.tier]
    position_name = _TRANSFER_POSITION_NAMES[position]
    return FootballShopCard(
        card_id=transfer.card_id,
        name=f"{tier_name} {position_name} Transfer: {player_type.name}",
        description=(
            f"{position_name}: {player_type.name} ({player_type.perk.name}) joins for the rest "
            f"of the run with {tier_name} Transfer stats (about {power} Power, {volatility}% "
            f"Volatility, {stamina}% Stamina). The current {position_name} leaves with every "
            f"upgrade bought for that player. One Transfer per position. {transfer.cost} AP."
        ),
        section=FootballShopSection.PLAYER_UPGRADES,
        rarity=(
            FootballShopRarity.RARE if transfer.tier is FootballTransferTier.RARE
            else FootballShopRarity.VERY_RARE
        ),
        cost=transfer.cost,
        eligible=lambda roster: roster.players[position].transfer is None,
        effect=_transfer_needs_stats,
        transfer=transfer,
    )


def _transfer_needs_stats(roster: FootballRoster) -> FootballRoster:
    raise ValueError("A Transfer is signed through FootballShop.buy_card with its rolled stats.")


def _transfer_catalog() -> tuple[FootballShopCard, ...]:
    """48 Rare Transfers (one per drafted specialist) and 8 Very Rare ones."""
    cards: list[FootballShopCard] = []
    for position in FootballPosition:
        for player_type in PLAYER_TYPES_BY_POSITION[position]:
            if player_type.partner_position is not None:
                cards.append(_transfer_card(FootballTransfer(
                    position, FootballTransferTier.RARE, player_type.type_id,
                )))
        cards.append(_transfer_card(FootballTransfer(
            position, FootballTransferTier.VERY_RARE,
            TRANSFER_TYPES_BY_POSITION[position].type_id,
        )))
    return tuple(cards)


def _transfer_stats_from_save_data(
    data: Mapping[str, Any], offers: list[FootballShopCard | None]
) -> dict[str, tuple[int, int, int]]:
    """Every visible Transfer offer has exactly one in-range roll, and nothing else."""
    transfers = {
        card.card_id: card.transfer for card in offers
        if card is not None and card.transfer is not None
    }
    if set(data) != set(transfers):
        raise UnsupportedSave("Transfer offer stats must match the visible Transfer offers.")
    stats: dict[str, tuple[int, int, int]] = {}
    for card_id, values in data.items():
        transfer = transfers[card_id]
        if not isinstance(values, list) or not transfer_stats_in_range(
            transfer.position, transfer.tier, tuple(values)
        ):
            raise UnsupportedSave(f"Transfer offer {card_id!r} has impossible stats.")
        stats[card_id] = (values[0], values[1], values[2])
    return stats


def _player_upgrade_card(
    upgrade: FootballUpgrade,
) -> FootballShopCard:
    return FootballShopCard(
        card_id=upgrade.upgrade_id,
        name=upgrade.name,
        description=upgrade.description,
        section=FootballShopSection.PLAYER_UPGRADES,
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
        section=FootballShopSection.COACH_UPGRADES,
        rarity=rarity,
        cost=cost,
        eligible=lambda _roster: True,
        effect=lambda roster: roster,
        coach_upgrade_effect=effect,
    )


def _coach_upgrade_catalog() -> tuple[FootballShopCard, ...]:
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
            uncommon,
            3,
        ),
        _coach_upgrade_card(
            "front_seven_film",
            "Front Seven Film",
            "Your D-line, linebackers, cornerbacks, and safeties gain +5% power "
            "when they contribute. Relative bonuses stack additively, up to +20%.",
            FootballCoachUpgradeKind.DEFENSE_POWER_BOOST,
            0.05,
            uncommon,
            3,
        ),
        _coach_upgrade_card(
            "rhythm_install",
            "Rhythm Install",
            "Reduce volatility of your offensive contributors by 15%, narrowing "
            "play-result spread. Reductions stack additively, capped at 30%.",
            FootballCoachUpgradeKind.OFFENSE_VOLATILITY_REDUCTION,
            0.15,
            rare,
            3,
        ),
        _coach_upgrade_card(
            "disguise_package",
            "Disguise Package",
            "Reduce volatility of your defensive contributors by 15%, narrowing "
            "play-result spread. Reductions stack additively, capped at 30%.",
            FootballCoachUpgradeKind.DEFENSE_VOLATILITY_REDUCTION,
            0.15,
            rare,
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
            uncommon,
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
            uncommon,
            3,
        ),
        _coach_upgrade_card(
            "booster_club_drive",
            "Booster Club Drive",
            "Add 1 AP to every later shop in this run. Does not change this "
            "shop; future-shop bonuses stack to +2 AP.",
            FootballCoachUpgradeKind.FUTURE_SHOP_AP,
            1,
            rare,
            4,
        ),
        _coach_upgrade_card(
            "facilities_fund",
            "Facilities Fund",
            "Add 1 AP to every later shop in this run. Does not change this "
            "shop; future-shop bonuses stack to +2 AP.",
            FootballCoachUpgradeKind.FUTURE_SHOP_AP,
            1,
            rare,
            5,
        ),
        _coach_upgrade_card(
            "bye_week",
            "Bye Week",
            "Skip this week's game without a match result or record change. "
            "Immediately end this shop; this one-time event is available once "
            "per run.",
            FootballCoachUpgradeKind.BYE_WEEK,
            0,
            FootballShopRarity.VERY_RARE,
            6,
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
            rare,
            3,
        ),
        _coach_upgrade_card(
            "huddle_up",
            "Huddle Up",
            "Normal offensive card plays use 10% more clock, relative to the "
            "printed duration. Changes stack and clamp to 75%-125%; round "
            "half-up to whole seconds, minimum 1. Incomplete passes still use "
            "5 seconds; conversions and special teams keep their timing.",
            FootballCoachUpgradeKind.OFFENSIVE_PLAY_CLOCK_DELTA,
            0.10,
            rare,
            3,
        ),
        _coach_upgrade_card(
            "vertical_threat",
            "Vertical Threat",
            "Deep Pass-family result-calculation yards improve by 10% after "
            "additive perks and before the -5 to 25 yard cap. Negative gains "
            "become 10% less negative; zero stays zero. Opposing family effects "
            "combine additively before the direction is applied. Incomplete "
            "passes and interceptions remain zero; play risks and breakaway gains are unchanged.",
            FootballCoachUpgradeKind.OFFENSIVE_FAMILY_YARDAGE_DELTA,
            0.10,
            rare,
            3,
            family=FootballCardFamily.DEEP_PASS,
        ),
        _coach_upgrade_card(
            "pattern_match",
            "Option Fit Clinic",
            "When your defense selects an Option-family defense call, reduce "
            "opposing Option-family result-calculation yards by 10% after "
            "additive perks and before the -5 to 25 yard cap. Negative gains "
            "become 10% more negative; zero stays zero. Opposing family effects "
            "combine additively before the direction is applied. Incomplete "
            "passes and interceptions remain zero; play risks and breakaway gains are unchanged.",
            FootballCoachUpgradeKind.DEFENSIVE_FAMILY_YARDAGE_REDUCTION,
            0.10,
            rare,
            3,
            family=FootballCardFamily.OPTION,
        ),
        _coach_upgrade_card(
            "ball_security_clinic",
            "Ball-Security Clinic",
            "Reduce your offense's conditional interception chance by 20% "
            "relative after matchup and coach adjustments; fumble risk is "
            "unchanged.",
            FootballCoachUpgradeKind.INTERCEPTION_RISK_REDUCTION,
            0.20,
            rare,
            3,
        ),
        _coach_upgrade_card(
            "field_goal_lab",
            "Field-Goal Lab",
            "Add 5 percentage points to conditional make probability given an "
            "unblocked field goal, at every distance, capped at 100%. "
            "Field-Goal Lab does not change block chance; other upgrades can. "
            "Overall make chance still accounts for the possibility of a block.",
            FootballCoachUpgradeKind.FIELD_GOAL_ACCURACY_BONUS,
            0.05,
            rare,
            4,
        ),
        _coach_upgrade_card(
            "clean_pocket_protection",
            "Clean-Pocket Protection",
            "Reduce your punt and field-goal block chance by 25% relative. "
            "Reductions stack to a 75% cap. Extra-point block chance is unchanged.",
            FootballCoachUpgradeKind.BLOCKED_KICK_RISK_REDUCTION,
            0.25,
            uncommon,
            3,
        ),
        _coach_upgrade_card(
            "punt_return_lane",
            "Punt Return Lane",
            "Add 2 yards to each punt return your team makes. Non-scoring "
            "returns stop one yard short of the goal line; return chance is "
            "unchanged.",
            FootballCoachUpgradeKind.PUNT_RETURN_YARDS_BONUS,
            2,
            uncommon,
            2,
        ),
        _coach_upgrade_card(
            "kickoff_return_lane",
            "Kickoff Return Lane",
            "Add 2 yards to each kickoff return your team makes. Non-scoring "
            "returns stop one yard short of the goal line; touchback and "
            "touchdown chances are unchanged.",
            FootballCoachUpgradeKind.KICKOFF_RETURN_YARDS_BONUS,
            2,
            uncommon,
            2,
        ),
    )


PLAYER_UPGRADE_CATALOG = _player_upgrade_catalog()
TRANSFER_CATALOG = _transfer_catalog()
COACH_UPGRADE_CATALOG = _coach_upgrade_catalog()
