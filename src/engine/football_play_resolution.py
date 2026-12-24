"""Resolving an offensive snap."""

from __future__ import annotations

from dataclasses import replace

from src.engine.football import FootballMatchState, FootballPerkActivation, FootballPlayResult
from src.engine.football_card_effects import play_clock_seconds, snap_situation
from src.engine.football_clock import clock_used, run_clock
from src.engine.football_decks import (
    BONUS_CARD_CATALOG,
    OFFENSIVE_PLAY_CATALOG,
)
from src.engine.football_enums import (
    CALL_KEYS,
    PASS_FAMILIES,
    PLAY_KEYS,
    FootballAwaitedAction,
    FootballMatchStatus,
    FootballPlayerPerkKind,
    FootballTeamSide,
    FootballTurnoverType,
    OffensivePlayAction,
)
from src.engine.football_estimates import _play_perk_effect_messages, calculate_match_play_estimate
from src.engine.football_match_flow import (
    _add_score,
    _after_possession_change,
    _complete_match,
    _overtime_after_drive,
    _overtime_second_team_leads,
    _record_event,
    _redeals_hands,
)
from src.engine.football_perk_context import YARD_PERKS, lead_perks, perk_history
from src.engine.football_snap_roll import SnapKind, SnapRoll, roll_snap
from src.engine.football_rules import (
    FIRST_DOWN_YARDS,
    GOAL_LINE_YARDS,
    INCOMPLETE_PASS_CLOCK_SECONDS,
    SAFETY_POINTS,
    TOUCHBACK_START_YARDS,
    TOUCHDOWN_POINTS,
    _drive_yards_remaining,
    _opponent,
)


def _perks_that_worked(
    perks: tuple[FootballPerkActivation, ...], snap: SnapRoll,
) -> list[FootballPerkActivation]:
    """The perks the snap's result let work: yards count on a gain, Clock Killer when the
    clock ran, Home Run on a big play, and Ball Hawk on a takeaway. Bruiser always does."""
    K = FootballPlayerPerkKind
    worked = {
        K.CLOCK_KILLER: snap.kind is not SnapKind.INCOMPLETE,
        K.HOME_RUN: snap.breakaway,
        K.BALL_HAWK: snap.kind is SnapKind.TURNOVER,
        K.SPARK_PLUG: False,  # it draws after the snap, below
        **dict.fromkeys(YARD_PERKS, snap.kind is SnapKind.GAIN),
    }
    return [perk for perk in perks if worked.get(perk.kind, True)]


class PlayResolutionMixin:
    """Offensive snap resolution for ``FootballMatchSimulator``."""

    def resolve_offensive_play(
        self, play: OffensivePlayAction | str | None
    ) -> FootballMatchState:
        if isinstance(play, str):
            offense_deck = self._deck_for(self.state.possession, offensive=True)
            selected_bonus = next(
                (card for card in offense_deck.hand if card.copy_id == play),
                None,
            )
            if selected_bonus is not None and selected_bonus.card_id in BONUS_CARD_CATALOG:
                return self.resolve_bonus_card(play)
        self._require_action(FootballAwaitedAction.OFFENSIVE_PLAY)
        scheme = self.state.current_drive_defensive_scheme
        if scheme is None:
            raise ValueError("A defensive scheme must be chosen before the snap.")
        previous_period = self.state.period
        offensive_side = self.state.possession
        defensive_side = _opponent(offensive_side)
        play, selected_card = self._select_offensive_card(play)
        if offensive_side is FootballTeamSide.TEAM_A:
            self._challenge_snapshot = self.state
            self._challenge_play_copy_id = (
                selected_card.copy_id if selected_card is not None else None
            )

        pre = self.state
        family = OFFENSIVE_PLAY_CATALOG[play.value].family
        offense_lead = PLAY_KEYS[play].lead
        defense_lead = CALL_KEYS[scheme].lead
        estimate = calculate_match_play_estimate(pre, play, scheme=scheme, offense_copy=selected_card)
        offense_power = estimate.matchup.offense
        defense_power = estimate.matchup.defense
        remaining = _drive_yards_remaining(pre.offense_field_position)
        line_to_gain = max(0.1, min(pre.yards_to_go, remaining))
        # Step 1: one roll on the match RNG decides the snap (``roll_snap``); the estimate
        # already holds the leads' perks.
        snap = roll_snap(self.rng, estimate)
        is_pass = family in PASS_FAMILIES
        yards, breakaway = snap.yards, snap.breakaway
        turnover = snap.kind is SnapKind.TURNOVER
        incomplete = snap.kind is SnapKind.INCOMPLETE
        turnover_type = None if not turnover else (
            FootballTurnoverType.INTERCEPTION if is_pass else FootballTurnoverType.FUMBLE
        )
        activations = _perks_that_worked(estimate.player_perks, snap)

        perk_effects = list(_play_perk_effect_messages(
            estimate,
            play,
            incomplete=incomplete,
            turnover=turnover,
        ))

        # Step 2: clock. Card time x coach multiplier, plus Clock Killer's seconds.
        offense_upgrades = (
            pre.team_a_coach_upgrades
            if offensive_side is FootballTeamSide.TEAM_A
            else pre.team_b_coach_upgrades
        )
        if incomplete:
            clock_cost = INCOMPLETE_PASS_CLOCK_SECONDS
        else:
            # The card time with coach upgrades, then its effect (two-minute: half).
            clock_cost = play_clock_seconds(play, offense_upgrades, snap_situation(pre, offensive_side))
            clock_cost += int(sum(
                activation.value for activation in activations
                if activation.kind is FootballPlayerPerkKind.CLOCK_KILLER
            ))
            clock_cost = max(1, clock_cost)

        positive_gain = yards > 0
        if positive_gain:
            yards = min(yards, remaining)
        new_position = pre.offense_field_position + yards
        touchdown = False
        first_down = False
        turnover_on_downs = False
        points_scored = 0
        scoring_team: FootballTeamSide | None = None
        drive_ended = True
        after_safety_kickoff = False
        if new_position <= 0 and yards < 0:
            scoring_team = defensive_side
            points_scored = SAFETY_POINTS
            scored = _add_score(pre, scoring_team, SAFETY_POINTS)
            next_state = _after_possession_change(
                scored,
                possession=scoring_team,
                field_position=TOUCHBACK_START_YARDS,
                clock_cost=clock_cost,
            )
            next_state = self._finish_action(next_state, points=SAFETY_POINTS)
            after_safety_kickoff = True
        elif new_position >= GOAL_LINE_YARDS and positive_gain:
            touchdown = True
            drive_ended = False  # the conversion still belongs to this drive
            scoring_team = offensive_side
            points_scored = TOUCHDOWN_POINTS
            scored = _add_score(pre, scoring_team, TOUCHDOWN_POINTS)
            next_state = self._conversion_state(
                replace(
                    scored,
                    game_clock_seconds=run_clock(pre, clock_cost),
                ),
                scoring_team,
                scheme,
            )
        elif turnover:
            return_yards = (
                estimate.interception_return_yards
                if is_pass
                else 0.0
            )
            if return_yards:
                perk_effects.append("Ball-Hawk: +10 interception return yards")
            return_field_position = 100.0 - new_position + return_yards
            if return_yards and return_field_position >= GOAL_LINE_YARDS:
                scoring_team = defensive_side
                points_scored = TOUCHDOWN_POINTS
                scored = _add_score(pre, scoring_team, points_scored)
                next_state = self._conversion_state(
                    replace(
                        scored,
                        game_clock_seconds=run_clock(pre, clock_cost),
                    ),
                    scoring_team,
                    scheme,
                )
            else:
                next_state = _after_possession_change(
                    pre,
                    possession=defensive_side,
                    field_position=return_field_position,
                    clock_cost=clock_cost,
                )
        else:
            first_down = yards >= line_to_gain
            remaining_goal_distance = _drive_yards_remaining(new_position)
            if first_down:
                next_yards_to_go = min(FIRST_DOWN_YARDS, remaining_goal_distance)
                if next_yards_to_go <= 0:
                    next_yards_to_go = FIRST_DOWN_YARDS
                next_state = replace(
                    pre,
                    down=1,
                    yards_to_go=next_yards_to_go,
                    offense_field_position=new_position,
                    game_clock_seconds=run_clock(pre, clock_cost),
                    awaited_action=FootballAwaitedAction.OFFENSIVE_PLAY,
                )
                drive_ended = False
            elif pre.down == 4:
                turnover_on_downs = True
                next_state = _after_possession_change(
                    pre,
                    possession=defensive_side,
                    field_position=100.0 - new_position,
                    clock_cost=clock_cost,
                )
            else:
                next_down = min(pre.down + 1, 4)
                next_state = replace(
                    pre,
                    down=next_down,
                    yards_to_go=max(0.1, line_to_gain - yards),
                    offense_field_position=new_position,
                    game_clock_seconds=run_clock(pre, clock_cost),
                    awaited_action=(
                        FootballAwaitedAction.FOURTH_DOWN_DECISION
                        if next_down == 4
                        else FootballAwaitedAction.OFFENSIVE_PLAY
                    ),
                )
                drive_ended = False
        if pre.period >= 3 and next_state.status is FootballMatchStatus.IN_PROGRESS:
            # College overtime: a defensive score ends the game at once; so does
            # the round's second team taking the lead (no try after its
            # touchdown); any other drive end hands over or ends the round.
            if points_scored and scoring_team is defensive_side:
                next_state = _complete_match(next_state)
            elif touchdown:
                if _overtime_second_team_leads(next_state, offensive_side):
                    next_state = _complete_match(next_state)
            elif drive_ended:
                next_state = _overtime_after_drive(next_state, offensive_side)
        if not points_scored:
            next_state = self._finish_action(next_state)

        # Step 3: cards. The played card cycles, then the leads' card perks, then the
        # end-of-drive trim.
        self._cycle_played_card(offensive_side, offensive=True, card=selected_card)
        if first_down:
            for perk in lead_perks(pre, offensive_side, offense_lead):
                if perk.kind is FootballPlayerPerkKind.SPARK_PLUG:
                    drawn = self._draw_cards(offensive_side, offensive=True, count=int(perk.value("cards")))
                    if drawn:
                        activations.append(FootballPerkActivation(
                            perk.kind, offensive_side, offense_lead, float(drawn)))
        takeaway = turnover or turnover_on_downs
        for perk in lead_perks(pre, defensive_side, defense_lead):
            if (
                perk.kind is FootballPlayerPerkKind.PICKPOCKET and pre.down == 3
                and not (first_down or touchdown or turnover or points_scored)
                and self._churn_random_card(offensive_side, offensive=True, replace_card=False)
            ):
                activations.append(FootballPerkActivation(
                    perk.kind, defensive_side, defense_lead, perk.value("cards")))
            elif perk.kind is FootballPlayerPerkKind.BOUNTY_HUNTER and takeaway:
                left = perk.value("cap") - perk_history(pre).bounty(defensive_side, defense_lead)
                if left > 0:
                    activations.append(FootballPerkActivation(
                        perk.kind, defensive_side, defense_lead, min(left, perk.value("ap"))))
        if drive_ended:
            self._end_drive(
                offensive_side,
                redeal=_redeals_hands(previous_period, next_state.period),
                challengeable=takeaway,
            )

        result = FootballPlayResult(
            offensive_play=play,
            yards_gained=yards,
            clock_seconds_used=clock_used(pre, clock_cost),
            points_scored=points_scored,
            turnover=turnover,
            possession_changed=turnover or turnover_on_downs or bool(points_scored),
            defensive_scheme=scheme,
            incomplete=incomplete,
            offense_power=offense_power,
            defense_power=defense_power,
            perk_effects=tuple(perk_effects),
            turnover_on_downs=turnover_on_downs,
            turnover_type=turnover_type,
            perk_activations=tuple(activations),
            breakaway=breakaway and not turnover and yards > 0,
        )
        self.state = _record_event(
            self._with_current_decks(next_state),
            action=play,
            play_result=result,
            points_scored=points_scored,
            scoring_team=scoring_team,
            clock_seconds_used=result.clock_seconds_used,
            perk_effects=result.perk_effects,
            perk_activations=result.perk_activations,
            card_id=play.value,
            card_copy_id=(
                selected_card.copy_id if selected_card is not None else None
            ),
        )
        if after_safety_kickoff and self.state.period == previous_period:
            self.state = self._resolve_kickoff(self.state, offensive_side)
        return self._finish_play_action(
            self.state,
            offensive_side,
            selected_card,
            previous_period=previous_period,
            challengeable=result.turnover or result.turnover_on_downs,
        )
