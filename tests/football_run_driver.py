"""A seeded driver that plays a football run through its human decisions.

Shared by the run-save tests. Each step makes one human decision (including
shop purchases, unlocks, Next Day, removals, bonus cards, fourth downs,
conversions, and Challenge responses) chosen only from the controller state
and the given ``random.Random``, so two controllers in the same state given
identically seeded drivers make identical choices.
"""

from __future__ import annotations

import random

from src.engine.football_enums import (
    FootballCoinTossAction,
    FootballConversionAction,
    FootballFourthDownAction,
    FootballPosition,
)
from src.engine.football_ai_settings import FootballAIDifficulty
from src.engine.football_appearance import POSITION_ART, FootballPlayerAppearance
from src.engine.football_coaches import FootballCoachOffer, FootballCoachSide, coach_for_id
from src.engine.football_controller import FootballGameController
from src.engine.football_run_state import FootballHumanDecision
from src.engine.football_card_upgrades import upgradable
from src.engine.football_shop_models import MIN_PLAYBOOK_DECK_SIZE


def receive_opening_kickoff(controller: FootballGameController) -> None:
    """Settle a just-started match's opening coin toss so the human receives
    (the pre-step-15 start): call heads, then RECEIVE if the human won; if the
    rival won, the test makes its choice KICK directly on the simulator (the
    AI's own 50/50 choice is covered by the toss tests). No-op otherwise."""
    if controller.state.human_decision is not FootballHumanDecision.COIN_TOSS:
        return
    simulator = controller._require_simulator()
    simulator.resolve_coin_toss(FootballCoinTossAction.CALL_HEADS)
    if simulator.state.match_events[-1].toss_winner.value == "team_a":
        controller.choose_toss(FootballCoinTossAction.RECEIVE)
    else:
        simulator.resolve_toss_choice(FootballCoinTossAction.KICK)
        controller._advance_match()


def kick_off_opening(controller: FootballGameController) -> None:
    """Like ``receive_opening_kickoff``, but the rival receives first."""
    if controller.state.human_decision is not FootballHumanDecision.COIN_TOSS:
        return
    simulator = controller._require_simulator()
    simulator.resolve_coin_toss(FootballCoinTossAction.CALL_HEADS)
    if simulator.state.match_events[-1].toss_winner.value == "team_a":
        controller.choose_toss(FootballCoinTossAction.KICK)
    else:
        simulator.resolve_toss_choice(FootballCoinTossAction.RECEIVE)
        controller._advance_match()


def new_controller(seed: int, difficulty: FootballAIDifficulty = FootballAIDifficulty.STANDARD
                   ) -> FootballGameController:
    rng = random.Random(seed)
    return FootballGameController(
        "Save Owls",
        difficulty=difficulty,
        builder_seed=rng.getrandbits(64),
        shop_seed=rng.getrandbits(64),
        ai_seed=rng.getrandbits(64),
        match_seed=rng.getrandbits(64),
    )


def offer_staff(owner, *coach_ids: str) -> None:
    """Make sure a controller's (or team builder's) offer has these head coaches: a run offers
    only three a side, and most tests need two particular ones."""
    builder = getattr(owner, "_builder", owner)
    offer = builder.coach_offer
    sides = [list(offer.offense), list(offer.defense)]
    for coach_id in coach_ids:
        coach = coach_for_id(coach_id)
        side = sides[coach.side is FootballCoachSide.DEFENSE]
        if coach not in side:
            side[0 if side[0].coach_id not in coach_ids else 1] = coach
    builder._coach_offer = FootballCoachOffer(*map(tuple, sides))


def hire(owner, offense: str = "run_heavy", defense: str = "takeaways"):
    """Hire these two coaches, offered this run or not."""
    offer_staff(owner, offense, defense)
    return owner.hire_staff(offense, defense)


def _appearance(position: FootballPosition, rng: random.Random) -> FootballPlayerAppearance:
    def color() -> tuple[int, int, int]:
        return (rng.randrange(256), rng.randrange(256), rng.randrange(256))

    return FootballPlayerAppearance(POSITION_ART[position], color(), color(), color())


def _shop_step(controller: FootballGameController, rng: random.Random) -> None:
    shop = controller.state.shop
    assert shop is not None
    if shop.pending_removal is not None and shop.pending_removal.card_upgrade is not None:
        upgrade = shop.pending_removal.card_upgrade
        targets = [
            card for card in shop.offensive_deck + shop.defensive_deck if upgradable(card, upgrade)
        ]
        if targets and rng.random() < 0.7:
            controller.upgrade_owned_card(rng.choice(targets).copy_id)
        else:
            controller.cancel_card_removal()
        return
    if shop.pending_removal is not None:
        removable = [
            card
            for deck in (shop.offensive_deck, shop.defensive_deck)
            if len(deck) > MIN_PLAYBOOK_DECK_SIZE
            for card in deck
        ]
        if removable and rng.random() < 0.7:
            controller.remove_owned_card(rng.choice(removable).copy_id)
        else:
            controller.cancel_card_removal()
        return
    roll = rng.random()
    if roll < 0.55:
        offers = [
            (slot.section, slot.slot_number - 1)
            for section in shop.sections
            for slot in section.slots
            if slot.unlocked and slot.card is not None and not slot.purchased
            and slot.card.cost <= shop.remaining_ap
        ]
        if offers:
            section, index = rng.choice(offers)
            try:
                controller.buy_shop_card(section, index)
                return
            except ValueError:
                pass
    elif roll < 0.7:
        unlocks = [
            (slot.section, slot.slot_number)
            for section in shop.sections
            for slot in section.slots
            if slot.can_unlock
        ]
        if unlocks:
            controller.unlock_shop_slot(*rng.choice(unlocks))
            return
    elif roll < 0.8 and shop.remaining_ap >= shop.next_day_price:
        controller.move_to_next_day()
        return
    controller.finish_shop()


def step(controller: FootballGameController, rng: random.Random) -> bool:
    """Make one human decision; False once the run has no decision left."""
    state = controller.state
    decision = state.human_decision
    if decision is None:
        return False
    match = state.match
    if decision is FootballHumanDecision.CHOOSE_COACH:
        offer = state.team_builder.coach_offer
        controller.hire_staff(rng.choice(offer.offense).coach_id, rng.choice(offer.defense).coach_id)
    elif decision is FootballHumanDecision.DRAFT_PLAYER:
        position = state.team_builder.required_position
        assert position is not None
        controller.choose_player(
            position, rng.randrange(3), appearance=_appearance(position, rng)
        )
    elif decision is FootballHumanDecision.SHOP:
        _shop_step(controller, rng)
    elif decision is FootballHumanDecision.OPEN_NEXT_SHOP:
        controller.enter_next_shop()
    elif decision is FootballHumanDecision.OFFENSIVE_PLAY:
        assert match is not None and match.team_a_offense_deck is not None
        hand = [card.copy_id for card in match.team_a_offense_deck.hand]
        rng.shuffle(hand)
        for copy_id in hand:
            try:
                controller.choose_offensive_play(copy_id)
                return True
            except ValueError:
                continue
        controller.choose_offensive_play(None)
    elif decision is FootballHumanDecision.DEFENSIVE_SCHEME:
        assert match is not None and match.team_a_defense_deck is not None
        hand = match.team_a_defense_deck.hand
        controller.choose_defensive_scheme(rng.choice(hand).copy_id if hand else None)
    elif decision is FootballHumanDecision.FOURTH_DOWN:
        # Mostly sensible calls (so seeded runs last long enough to reach late-run
        # phases), with a random call now and then.
        assert match is not None
        if rng.random() < 0.2:
            choice = rng.choice(list(FootballFourthDownAction))
        elif match.yards_to_go <= 2 or match.offense_field_position >= 65:
            choice = (
                FootballFourthDownAction.FIELD_GOAL
                if match.yards_to_go > 2 and match.offense_field_position >= 70
                else FootballFourthDownAction.GO_FOR_IT
            )
        else:
            choice = FootballFourthDownAction.PUNT
        controller.choose_fourth_down(choice)
    elif decision is FootballHumanDecision.CONVERSION:
        if state.challenge_available and rng.random() < 0.5:
            controller.challenge_touchdown()
        elif rng.random() < 0.5:
            controller.choose_conversion(FootballConversionAction.EXTRA_POINT)
        else:
            assert match is not None and match.team_a_offense_deck is not None
            from src.engine.football_decks import OFFENSIVE_PLAY_CATALOG

            plays = [
                card.copy_id for card in match.team_a_offense_deck.hand
                if card.card_id in OFFENSIVE_PLAY_CATALOG
            ]
            controller.choose_conversion(
                FootballConversionAction.TWO_POINT, rng.choice(plays) if plays else None
            )
    elif decision is FootballHumanDecision.CHALLENGE:
        controller.respond_to_challenge(rng.random() < 0.6)
    elif decision is FootballHumanDecision.COIN_TOSS:
        controller.call_coin_toss(rng.choice(
            (FootballCoinTossAction.CALL_HEADS, FootballCoinTossAction.CALL_TAILS)
        ))
    elif decision is FootballHumanDecision.TOSS_CHOICE:
        assert match is not None
        controller.choose_toss(rng.choice(
            (FootballCoinTossAction.OFFENSE_FIRST, FootballCoinTossAction.DEFENSE_FIRST)
            if match.period >= 3
            else (FootballCoinTossAction.RECEIVE, FootballCoinTossAction.KICK)
        ))
    else:  # pragma: no cover - every decision is handled above
        raise AssertionError(decision)
    return True


def seeds_first(known: tuple[int, ...], count: int) -> list[int]:
    """``known`` seeds, then the rest of ``range(count)``.

    Seed searches try the seeds that reached their goal when they were last
    measured first, so they stay cheap, and still search every seed if a game
    change moves the goal elsewhere.
    """
    return list(known) + [seed for seed in range(count) if seed not in known]


def settle_desktop_toss(desktop, *, receive: bool = True) -> None:
    """A desktop's just-started match: settle the opening toss (the human receives,
    or kicks with ``receive=False``) and close the COIN TOSS popup, so tests start
    on the first real decision as before step 15."""
    controller = desktop.football_controller
    if controller is None:
        return
    (receive_opening_kickoff if receive else kick_off_opening)(controller)
    screen = desktop.run_screen
    screen.state = controller.state
    import pygame

    from src.ui.layout import LOGICAL_SIZE

    desktop.router.draw(pygame.Surface(LOGICAL_SIZE))
    if screen.match_screen.toss is not None:
        screen.match_screen.close_toss()
    screen.buttons = []
    desktop.router.draw(pygame.Surface(LOGICAL_SIZE))
