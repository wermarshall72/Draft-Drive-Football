"""Touchdown tries: extra points, two-point tries, and finishing a scoring sequence."""

from __future__ import annotations

from dataclasses import replace

from src.engine.football import FootballCardCopy, FootballMatchState, FootballPerkActivation
from src.engine.football_enums import (
    DefensiveSchemeAction,
    FootballAwaitedAction,
    FootballConversionAction,
    FootballMatchStatus,
    FootballPlayerPerkKind,
    FootballTeamSide,
    OffensivePlayAction,
)
from src.engine.football_estimates import _play_perk_effect_messages, calculate_match_play_estimate
from src.engine.football_kicking import kick_rush_bonus
from src.engine.football_match_flow import (
    _add_score,
    _advance_period_if_expired,
    _overtime_after_drive,
    _record_event,
    _redeals_hands,
)
from src.engine.football_rules import (
    _PASS_PLAYS,
    EXTRA_POINT_BLOCK_CHANCE,
    EXTRA_POINT_SUCCESS_CHANCE,
    FIRST_DOWN_YARDS,
    TOUCHBACK_START_YARDS,
    TWO_POINT_RETURN_TOUCHDOWN_CHANCE,
    _opponent,
)


class ConversionsMixin:
    """Extra points and two-point tries for ``FootballMatchSimulator``."""

    @staticmethod
    def _conversion_state(
        state: FootballMatchState,
        team: FootballTeamSide,
        defensive_scheme: DefensiveSchemeAction,
    ) -> FootballMatchState:
        return replace(
            state,
            possession=team,
            down=1,
            yards_to_go=2.0,
            offense_field_position=98.0,
            awaited_action=FootballAwaitedAction.CONVERSION,
            current_drive_defensive_scheme=defensive_scheme,
            conversion_team=team,
        )

    def _finish_scoring_sequence(
        self,
        state: FootballMatchState,
        *,
        kickoff_team: FootballTeamSide,
        previous_period: int,
    ) -> FootballMatchState:
        self.state = state
        if (
            state.status is FootballMatchStatus.IN_PROGRESS
            and state.period < 3
            and state.period == previous_period
        ):
            state = self._resolve_kickoff(state, kickoff_team)
            self.state = state
        self._reset_for_period_boundary(previous_period)
        return self.state

    def resolve_conversion(
        self,
        action: FootballConversionAction,
        play: OffensivePlayAction | str | None = None,
    ) -> FootballMatchState:
        if not isinstance(action, FootballConversionAction):
            raise ValueError("Conversion choice must be a FootballConversionAction.")
        if action is FootballConversionAction.EXTRA_POINT and play is not None:
            raise ValueError("An extra-point attempt cannot select an offensive card.")
        self._require_action(FootballAwaitedAction.CONVERSION)
        team = self.state.conversion_team
        scheme = self.state.current_drive_defensive_scheme
        if team is None or scheme is None:
            raise RuntimeError("The conversion state is missing its team or defense.")
        previous_period = self.state.period
        scoring_team: FootballTeamSide | None = None
        points = 0
        blocked = False
        gross_yards: float | None = None
        perk_effects: tuple[str, ...] = ()
        description: str
        selected_play: OffensivePlayAction | None = None
        selected_card: FootballCardCopy | None = None

        activations: list[FootballPerkActivation] = []
        if action is FootballConversionAction.EXTRA_POINT:
            rush = kick_rush_bonus(self.state, team)
            blocked = self.rng.random() < EXTRA_POINT_BLOCK_CHANCE + rush
            if blocked and rush:
                activations.append(FootballPerkActivation(
                    FootballPlayerPerkKind.KICK_RUSH, _opponent(team),
                ))
            if blocked:
                description = "Extra point blocked"
                if self.rng.random() < TWO_POINT_RETURN_TOUCHDOWN_CHANCE:
                    scoring_team = _opponent(team)
                    points = 2
                    description = "Blocked extra point returned for two"
            elif self.rng.random() < EXTRA_POINT_SUCCESS_CHANCE:
                scoring_team = team
                points = 1
                description = "Extra point good"
            else:
                description = "Extra point missed"
        else:
            play, selected_card = self._select_offensive_card(play)
            selected_play = play
            estimate = calculate_match_play_estimate(
                self.state,
                play,
                scheme=scheme,
                is_conversion=True,
            )
            activations.extend(estimate.player_perks)
            gross_yards = max(
                0.0,
                estimate.yards_on_success
                + self.rng.uniform(
                    -estimate.yardage_spread,
                    estimate.yardage_spread,
                ),
            )
            incomplete = False
            turnover = False
            if play in _PASS_PLAYS and not estimate.keep_read:
                roll = self.rng.random()
                incomplete = roll < estimate.incomplete_probability
                turnover = (
                    not incomplete
                    and roll
                    < estimate.incomplete_probability
                    + (1.0 - estimate.incomplete_probability)
                    * estimate.turnover_probability
                )
            else:
                turnover = self.rng.random() < estimate.turnover_probability
            pass_turnover = play in _PASS_PLAYS and not estimate.keep_read
            if turnover and self.rng.random() < TWO_POINT_RETURN_TOUCHDOWN_CHANCE:
                scoring_team = _opponent(team)
                points = 2
                description = "Two-point attempt returned for two"
            elif not incomplete and not turnover and gross_yards >= 2.0:
                scoring_team = team
                points = 2
                description = f"Two-point {play.value.replace('_', ' ')} successful"
            else:
                result = (
                    "intercepted"
                    if turnover and pass_turnover
                    else "fumbled"
                    if turnover
                    else "incomplete"
                    if incomplete
                    else f"stopped at {gross_yards:.1f} yards"
                )
                description = (
                    f"Two-point {play.value.replace('_', ' ')} {result}"
                )
            perk_effects = _play_perk_effect_messages(
                estimate,
                play,
                incomplete=incomplete,
                turnover=turnover,
            )
            if selected_card is not None:
                self._cycle_played_card(team, offensive=True, card=selected_card)

        state = self.state
        if points:
            if scoring_team is None:
                raise RuntimeError("A successful conversion must identify its scorer.")
            state = _add_score(state, scoring_team, points)
        state = replace(
            state,
            down=1,
            yards_to_go=FIRST_DOWN_YARDS,
            offense_field_position=TOUCHBACK_START_YARDS,
            awaited_action=FootballAwaitedAction.DEFENSIVE_SCHEME,
            current_drive_defensive_scheme=None,
            conversion_team=None,
        )
        if state.period >= 3:
            state = _overtime_after_drive(state, team)  # the try ends the drive
        else:
            state = _advance_period_if_expired(state, self.rng)
        if state.status is FootballMatchStatus.IN_PROGRESS:
            # The two-point try (or PAT) ends the scoring drive.
            activations.extend(self._end_drive(
                team, scheme, touchdown_scored=True,
                redeal=_redeals_hands(previous_period, state.period),
            ))
            state = self._with_current_decks(state)
        self.state = _record_event(
            state,
            action=action,
            points_scored=points,
            scoring_team=scoring_team,
            description=description,
            gross_yards=gross_yards,
            blocked=blocked,
            clock_seconds_used=0,
            perk_effects=perk_effects,
            perk_activations=tuple(activations),
            card_id=selected_play.value if selected_play is not None else None,
            card_copy_id=(
                selected_card.copy_id if selected_card is not None else None
            ),
        )
        self._challenge_snapshot = None
        self._challenge_play_copy_id = None
        if self.state.status is FootballMatchStatus.COMPLETED:
            return self.state
        return self._finish_scoring_sequence(
            self.state,
            kickoff_team=team,
            previous_period=previous_period,
        )
