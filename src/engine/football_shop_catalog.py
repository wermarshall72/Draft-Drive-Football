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
    POSITION_CODES,
    TRANSFER_BASE_STATS,
    TRANSFER_PERKS,
    is_transfer_roll,
)
from src.engine.football_roster import FootballPlayer, FootballRoster
from src.engine.football_card_upgrades import CARD_UPGRADE_NAMES
from src.engine.football_effect_lines import (
    BYE_WEEK_LINE,
    CARD_LINES,
    CARD_UPGRADE_LINES,
    REMOVAL_LINE,
    coach_line,
    payday_line,
    sponsor_line,
)
from src.engine.football_shop_models import (
    UPGRADE_STAT_NAMES,
    BYE_WEEK_COST,
    CARD_REMOVAL_COST,
    CARD_UPGRADE_COSTS,
    PAYDAY_COST,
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
    FootballCardEffect.DRAWS: FootballShopRarity.UNCOMMON,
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
                    description=(CARD_LINES[definition.effect].text if definition.effect is not None
                                 else definition.description),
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
            description=REMOVAL_LINE.text,
            section=FootballShopSection.PLAYBOOK,
            rarity=FootballShopRarity.RARE,
            cost=CARD_REMOVAL_COST,
            eligible=lambda _roster: True,
            effect=lambda roster: roster,
            is_removal=True,
        )
    )
    for upgrade, card_id, rarity in (
        (FootballCardUpgrade.POWER, "power-upgrade", FootballShopRarity.RARE),
        (FootballCardUpgrade.NO_TIRE, "no-tire-upgrade", FootballShopRarity.VERY_RARE),
    ):
        cards.append(
            FootballShopCard(
                card_id=card_id,
                name=CARD_UPGRADE_NAMES[upgrade],
                description=CARD_UPGRADE_LINES[upgrade].text,
                section=FootballShopSection.PLAYBOOK,
                rarity=rarity,
                cost=CARD_UPGRADE_COSTS[upgrade],
                eligible=lambda _roster: True,
                effect=lambda roster: roster,
                card_upgrade=upgrade,
            )
        )
    for payday, name in (
        (FootballPayday.RUN, "Run Payday"),
        (FootballPayday.PASS, "Pass Payday"),
        (FootballPayday.RUN_STOP, "Run Stop Payday"),
        (FootballPayday.PASS_STOP, "Pass Stop Payday"),
    ):
        cards.append(
            FootballShopCard(
                card_id=f"payday:{payday.value}",
                name=name,
                description=payday_line().text,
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
                    upgrade = FootballUpgrade(
                        upgrade_id=f"{position.value.lower()}_{stat.value}_{rarity.value}_{duration.value}",
                        name=f"{duration_name} {rarity_name} {position_name} {UPGRADE_STAT_NAMES[stat]} Upgrade",
                        description=f"{POSITION_CODES[position]} {effect}",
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


def _coach_catalog() -> tuple[FootballShopCard, ...]:
    """Every assistant coach: what it is worth (its magnitude) and the week its rarity
    unlocks. Caps and thresholds are in ``football_rules``; the card's words are its line
    (``football_effect_lines.coach_line``)."""
    common, uncommon, rare, very_rare = FootballShopRarity
    kinds = FootballCoachUpgradeKind
    costs = {common: 3, uncommon: 3, rare: 4, very_rare: 6}

    def coach(upgrade_id, name, kind, magnitude, rarity, family=None) -> FootballShopCard:
        effect = FootballCoachUpgradeEffect(
            upgrade_id=upgrade_id, kind=kind, magnitude=magnitude, family=family)
        return FootballShopCard(
            card_id=upgrade_id,
            name=name,
            description=coach_line(effect).text,
            section=FootballShopSection.TEAM,
            rarity=rarity,
            cost=costs[rarity],
            eligible=lambda _roster: True,
            effect=lambda roster: roster,
            coach_upgrade_effect=effect,
        )

    return (
        coach("two_minute_drill", "Two-Minute Drill", kinds.OFFENSE_POWER_BOOST, 3, common),
        coach("front_seven_film", "Front Seven Film", kinds.DEFENSE_POWER_BOOST, 3, common),
        coach("fourth_quarter_conditioning", "Fourth-Quarter Conditioning",
              kinds.OFFENSE_STAMINA_BOOST, 0.10, common),
        coach("iron_lungs", "Iron Lungs", kinds.DEFENSE_STAMINA_BOOST, 0.10, common),
        coach("tempo_install", "Tempo Install", kinds.OFFENSIVE_PLAY_CLOCK_DELTA, -0.10, uncommon),
        coach("vertical_threat", "Vertical Threat", kinds.OFFENSIVE_FAMILY_YARDAGE_DELTA, 1, common,
              FootballCardFamily.DEEP_PASS),
        coach("ball_security_clinic", "Ball-Security Clinic", kinds.INTERCEPTION_RISK_REDUCTION, 0.20, uncommon),
        coach("halftime_adjustments", "Halftime Adjustments", kinds.HALFTIME_TRAILING_POWER, 5, rare),
        coach("go_for_it_coach", "Go-For-It Coach", kinds.FOURTH_DOWN_PLAY, 2, common),
        coach("next_man_up", "Next Man Up", kinds.OFFENSE_POWER_FLOOR, 0.75, uncommon),
        coach("deep_rotation", "Deep Rotation", kinds.DEFENSE_POWER_FLOOR, 0.75, uncommon),
        coach("multiple_looks", "Multiple Looks", kinds.FAMILY_VARIETY_YARDS, 1, rare),
        coach("identity_offense", "Identity Offense", kinds.OFFENSIVE_IDENTITY_YARDS, 2, rare),
        coach("identity_defense", "Identity Defense", kinds.DEFENSIVE_IDENTITY_YARDS, 2, rare),
        coach("special_teams_coach", "Special Teams Coach", kinds.SPECIAL_TEAMS, 5, common),
        coach("balanced_attack", "Balanced Attack", kinds.FAMILY_SWITCH_YARDS, 2, uncommon),
        coach("keep_the_chains", "Keep the Chains", kinds.DRIVE_FIRST_DOWN_YARDS, 1, rare),
        coach("small_playbook", "Small Playbook", kinds.SMALL_PLAYBOOK_YARDS, 2, uncommon),
        coach("war_chest", "War Chest", kinds.SAVED_AP_POWER, 1, rare),
        coach("win_streak", "Win Streak", kinds.WIN_STREAK_POWER, 1, rare),
        coach("coach_of_the_year", "Coach of the Year", kinds.OTHER_COACHES_POWER, 2, very_rare),
        # Plan step 29, part 2: coaches that each reward a strategy.
        coach("ground_game", "Ground Game", kinds.RUN_STREAK_YARDS, 1, uncommon),
        coach("air_show", "Air Show", kinds.AFTER_COMPLETION_YARDS, 2, uncommon),
        coach("open_field", "Open Field", kinds.RUN_BIG_PLAY, 0.15, common),
        coach("bombs_away", "Bombs Away", kinds.PASS_BIG_PLAY, 0.15, common),
        coach("run_it_back", "Run It Back", kinds.REPEAT_PLAY_ENERGY, 1, uncommon),
        coach("star_treatment", "Star Treatment", kinds.MAIN_LEAD_POWER, 5, rare),
        coach("card_counter", "Card Counter", kinds.HAND_COUNT_YARDS, 1, rare),
        coach("run_stuffers", "Run Stuffers", kinds.RIVAL_RUN_LOSS, 0.05, common),
        coach("pass_blanket", "Pass Blanket", kinds.RIVAL_PASS_INCOMPLETE, 0.06, common),
        coach("run_blitz", "Run Blitz", kinds.RIVAL_RUN_FUMBLE, 0.02, uncommon),
        coach("pass_rush", "Pass Rush", kinds.RIVAL_PASS_SACK, 0.04, uncommon),
        coach("film_loop", "Film Loop", kinds.SAME_CALL_STREAK_YARDS, 1, rare),
        coach("disguise", "Disguise", kinds.CALL_VARIETY_YARDS, 1, rare),
        coach("takeaway_spark", "Takeaway Spark", kinds.TAKEAWAY_DRIVE_YARDS, 5, uncommon),
        coach("empty_hands", "Empty Hands", kinds.SHORT_HAND_YARDS, 1, rare),
        coach("heavy_legs", "Heavy Legs", kinds.TIRED_LEAD_YARDS, 5, uncommon),
        coach("bend_dont_break", "Bend Don't Break", kinds.ALLOWED_FIRST_DOWN_YARDS, 1, rare),
    )


def _sponsor_catalog() -> tuple[FootballShopCard, ...]:
    """One card per position; together they are one shop item (``shop_item_key``), and
    the shop's stream picks which position it is offered for."""
    return tuple(
        FootballShopCard(
            card_id=f"sponsor_{position.value.lower()}",
            name=f"{_TRANSFER_POSITION_NAMES[position]} Sponsor",
            description=sponsor_line().text,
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
    description=BYE_WEEK_LINE.text,
    section=FootballShopSection.TEAM,
    rarity=FootballShopRarity.VERY_RARE,
    cost=BYE_WEEK_COST,
    eligible=lambda _roster: True,
    effect=lambda roster: roster,
    is_bye_week=True,
)


PLAYER_UPGRADE_CATALOG = _player_upgrade_catalog()
TRANSFER_CATALOG = _transfer_catalog()
COACH_UPGRADE_CATALOG = _coach_catalog()
SPONSOR_CATALOG = _sponsor_catalog()
TEAM_CATALOG = (
    PLAYER_UPGRADE_CATALOG + TRANSFER_CATALOG + COACH_UPGRADE_CATALOG + SPONSOR_CATALOG
    + (BYE_WEEK_CARD,)
)
