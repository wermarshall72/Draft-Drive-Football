"""Resolving an offensive snap: drive-start perks, Hot Route, and the play itself."""

from __future__ import annotations

from dataclasses import replace

from src.engine.football import FootballMatchState, FootballPerkActivation, FootballPlayResult
from src.engine.football_clock import adjusted_offensive_play_clock_seconds, clock_used, run_clock
from src.engine.football_decks import (
    BONUS_CARD_CATALOG,
    DEFENSIVE_SCHEME_CATALOG,
    OFFENSIVE_PLAY_CATALOG,
)
from src.engine.football_enums import (
    DEFENSIVE_SCHEME_FAMILIES,
    PASS_FAMILIES,
    RUN_FAMILIES,
    DefensiveSchemeAction,
    FootballAutomaticAction,
    FootballAwaitedAction,
    FootballCardFamily,
    FootballConversionAction,
    FootballFourthDownAction,
    FootballMatchStatus,
    FootballPlayerPerkKind,
    FootballPosition,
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
from src.engine.football_perk_context import perk_history, team_perks
from src.engine.football_rules import (
    _PASS_PLAYS,
    FAMILY_PROFILES,
    FIRST_DOWN_YARDS,
    GOAL_LINE_YARDS,
    INCOMPLETE_PASS_CLOCK_SECONDS,
    MAX_NONSCORING_RETURN_FIELD_POSITION,
    SAFETY_POINTS,
    TOUCHBACK_START_YARDS,
    TOUCHDOWN_POINTS,
    _drive_yards_remaining,
    _opponent,
)


class PlayResolutionMixin:
    """Offensive snap resolution for ``FootballMatchSimulator``."""

    def _drive_start_perks(
        self, offense: FootballTeamSide, scheme: DefensiveSchemeAction
    ) -> list[FootballPerkActivation]:
        """Short Field (L5), Breathing Room (O6), and Read Keys (L4) as a drive starts."""
        state = self.state
        defense = _opponent(offense)
        offense_perks = team_perks(state, offense)
        activations: list[FootballPerkActivation] = []
        start = state.offense_field_position
        position = start
        entry = offense_perks.get(FootballPlayerPerkKind.SHORT_FIELD)
        if entry is not None and state.period <= 2 and self._previous_drive_punted_or_downs(offense):
            position += entry[1].value("yards")
            activations.append(FootballPerkActivation(
                FootballPlayerPerkKind.SHORT_FIELD, offense, entry[1].value("yards"),
            ))
        entry = offense_perks.get(FootballPlayerPerkKind.BREATHING_ROOM)
        if entry is not None and state.period <= 2 and start <= entry[1].value("threshold"):
            position += entry[1].value("yards")
            activations.append(FootballPerkActivation(
                FootballPlayerPerkKind.BREATHING_ROOM, offense, entry[1].value("yards"),
            ))
        if position != start:
            position = min(position, MAX_NONSCORING_RETURN_FIELD_POSITION)
            self.state = replace(
                state,
                offense_field_position=position,
                yards_to_go=min(FIRST_DOWN_YARDS, _drive_yards_remaining(position)),
            )
        if FootballPlayerPerkKind.READ_KEYS in team_perks(state, defense):
            activations.append(FootballPerkActivation(FootballPlayerPerkKind.READ_KEYS, defense))
        return activations

    def _previous_drive_punted_or_downs(self, offense: FootballTeamSide) -> bool:
        """Did the rival's drive just end in a punt or on downs (with no kickoff since)?"""
        for event in reversed(self.state.match_events):
            if event.action is FootballAutomaticAction.KICKOFF or isinstance(
                event.action, FootballConversionAction
            ):
                return False
            if event.action is FootballFourthDownAction.PUNT:
                return event.possession is offense
            if event.play_result is not None and event.play_result.turnover_on_downs:
                return event.possession is offense
            if isinstance(event.action, DefensiveSchemeAction):
                return False
        return False

    def _hot_route(self, offense: FootballTeamSide, scheme: DefensiveSchemeAction) -> bool:
        """Hot Route (W1): discard the countered hand card with the lowest expected yards."""
        deck = self._deck_for(offense, offensive=True)
        force_fold = (
            FootballPlayerPerkKind.FORCE_AND_FOLD in team_perks(self.state, _opponent(offense))
            and DEFENSIVE_SCHEME_FAMILIES[scheme] is FootballCardFamily.SCREEN_PASS
        )
        countered = []
        for index, card in enumerate(deck.hand):
            definition = OFFENSIVE_PLAY_CATALOG.get(card.card_id)
            if definition is None:
                continue
            if definition.family is DEFENSIVE_SCHEME_FAMILIES[scheme] or (
                force_fold and definition.family is FootballCardFamily.TOSS_RUN
            ):
                expected = calculate_match_play_estimate(
                    self.state, definition.action, scheme=scheme
                ).expected_yards
                countered.append((expected, index, card))
        if not countered:
            return False
        _, _, card = min(countered, key=lambda item: (item[0], item[1]))
        self._cycle_played_card(offense, offensive=True, card=card)
        return True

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
        history = perk_history(pre)
        offense_perks = team_perks(pre, offensive_side)
        defense_perks = team_perks(pre, defensive_side)
        K = FootballPlayerPerkKind

        def perk_of(perks, kind):
            entry = perks.get(kind)
            return entry[1] if entry is not None else None

        play_definition = OFFENSIVE_PLAY_CATALOG[play.value]
        family = play_definition.family
        defense_family = DEFENSIVE_SCHEME_FAMILIES[scheme]
        offense_slots = play_definition.contributors
        defense_slots = DEFENSIVE_SCHEME_CATALOG[scheme.value].contributors
        estimate = calculate_match_play_estimate(pre, play, scheme=scheme)
        activations: list[FootballPerkActivation] = list(estimate.player_perks)

        def fire(kind, team, value=0.0) -> None:
            activations.append(FootballPerkActivation(kind, team, float(value)))

        def unused(perks, kind, team, scope):
            perk = perk_of(perks, kind)
            if perk is None or history.used(kind, team, scope):
                return None
            return perk

        offense_power = estimate.matchup.offense
        defense_power = estimate.matchup.defense
        remaining = _drive_yards_remaining(pre.offense_field_position)
        line_to_gain = max(0.1, min(pre.yards_to_go, remaining))
        goal_to_go = pre.yards_to_go >= remaining
        qb_play = FootballPosition.QB in offense_slots
        no_gain = False  # Short Memory erased a fumble: a no-gain run
        grab = False  # Spectacular Grab caught an incompletion
        wrecking = False  # Wrecking Ball forced a tackle for loss
        # Steps 1-2: the estimate already holds every input perk; roll with the match RNG.
        yards = estimate.yards_on_success + self.rng.uniform(
            -estimate.yardage_spread,
            estimate.yardage_spread,
        )
        turnover = False
        incomplete = False
        sack = False
        turnover_type: FootballTurnoverType | None = None
        if family in PASS_FAMILIES:
            interception_threshold = (
                estimate.incomplete_probability
                + (1.0 - estimate.incomplete_probability)
                * estimate.turnover_probability
            )

            def roll_catch() -> str:
                roll = self.rng.random()
                if roll < estimate.incomplete_probability:
                    return "incomplete"
                if roll < interception_threshold:
                    return "interception"
                return "catch"

            # Step 2b: a stopped pass may be sacked before the throw (no catch roll,
            # no completion reroll or swaps; docs/strategy-proposal.md §4).
            if estimate.sack_probability and self.rng.random() < estimate.sack_probability:
                catch = "stop_sack"
            else:
                catch = roll_catch()
            # Step 3: completion reroll.
            if (
                catch not in ("catch", "stop_sack")
                and family is FootballCardFamily.DEEP_PASS
                and unused(offense_perks, K.CONTESTED_CATCH, offensive_side, "game")
            ):
                catch = roll_catch()
                fire(K.CONTESTED_CATCH, offensive_side, 1.0 if catch == "catch" else 0.0)
            # Step 4: result swaps, offense first, then the defense; at most one swap.
            swapped = False
            if (
                catch == "interception"
                and unused(offense_perks, K.PASS_PRO, offensive_side, "game")
            ):
                catch, swapped = "incomplete", True
                fire(K.PASS_PRO, offensive_side)
            if (
                not swapped and catch == "interception" and qb_play
                and unused(offense_perks, K.SHORT_MEMORY, offensive_side, "game")
            ):
                catch, swapped = "incomplete", True
                fire(K.SHORT_MEMORY, offensive_side)
            if (
                not swapped and catch == "incomplete" and pre.down >= 3 and not goal_to_go
                and FootballPosition.WR in offense_slots
                and unused(offense_perks, K.SPECTACULAR_GRAB, offensive_side, "game")
            ):
                catch, swapped, grab = "catch", True, True
                fire(K.SPECTACULAR_GRAB, offensive_side)
            if (
                not swapped
                and catch == "incomplete"
                and pre.down >= 3
                and FootballPosition.SAFETIES in defense_slots
                and unused(defense_perks, K.TIP_DRILL, defensive_side, "game")
            ):
                catch, swapped = "interception", True
                fire(K.TIP_DRILL, defensive_side)
            stunt = unused(defense_perks, K.STUNT_SACK, defensive_side, "drive")
            if (
                not swapped
                and catch == "incomplete"
                and stunt is not None
                and FootballPosition.D_LINE in defense_slots
            ):
                catch, swapped = "sack", True
                fire(K.STUNT_SACK, defensive_side, stunt.value("yards"))
            if catch == "incomplete":
                incomplete = True
                yards = 0.0
            elif catch == "interception":
                turnover = True
                turnover_type = FootballTurnoverType.INTERCEPTION
                yards = 0.0
            elif catch == "sack":
                sack = True
                yards = -stunt.value("yards")
            elif catch == "stop_sack":
                sack = True
                yards = -self.rng.uniform(1.0, FAMILY_PROFILES[family].max_sack)
        elif self.rng.random() < estimate.turnover_probability:
            if qb_play and unused(offense_perks, K.SHORT_MEMORY, offensive_side, "game"):
                # Step 4 (offense swap): the lost fumble becomes a no-gain run.
                no_gain = True
                yards = 0.0
                fire(K.SHORT_MEMORY, offensive_side)
            else:
                turnover = True
                turnover_type = FootballTurnoverType.FUMBLE
                yards = min(yards, 0.0)

        completed = (
            family in PASS_FAMILIES
            and not incomplete and not turnover and not sack
        )
        clean_run = family in RUN_FAMILIES and not turnover and not no_gain
        # Step 4b: the big-play roll on a clean run or catch (one match-RNG draw):
        # a tackle for loss (runs), else a breakaway, else the normal gain stands.
        breakaway = False
        if completed or clean_run:
            profile = FAMILY_PROFILES[family]
            loss_chance, breakaway_chance = estimate.big_play_chances()
            big_play_roll = self.rng.random()
            if big_play_roll < loss_chance:
                yards = min(yards, -self.rng.uniform(1.0, profile.max_loss))
            elif big_play_roll < loss_chance + breakaway_chance:
                yards = max(yards, self.rng.uniform(*profile.breakaway_yards))
                breakaway = True
        # Step 4c: Wrecking Ball (defense) wins over Second Gear (offense) on one play;
        # Keep Read's no-loss Toss Run is protected and keeps Wrecking Ball unspent.
        if (
            clean_run and pre.down >= 3 and not estimate.keep_read
            and unused(defense_perks, K.WRECKING_BALL, defensive_side, "game")
        ):
            before = yards
            yards = min(yards, -self.rng.uniform(1.0, FAMILY_PROFILES[family].max_loss))
            breakaway, wrecking = False, True
            fire(K.WRECKING_BALL, defensive_side, before - yards)
        perk = unused(offense_perks, K.SECOND_GEAR, offensive_side, "game")
        if (
            clean_run and not wrecking and not breakaway and perk is not None
            and family in (FootballCardFamily.TOSS_RUN, FootballCardFamily.INSIDE_RUN)
            and yards >= perk.value("yards")
        ):
            before = yards
            yards = max(yards, self.rng.uniform(*FAMILY_PROFILES[family].breakaway_yards))
            breakaway = True
            fire(K.SECOND_GEAR, offensive_side, min(yards, remaining) - before)
        if turnover or incomplete or sack or no_gain:
            # Additive-yard perks only pay on a gain.
            activations = [
                activation for activation in activations
                if activation.kind not in (K.CHECKDOWN, K.DOWNHILL)
            ]
        # Step 5: yards. Big gain, then the run floor, then defensive caps (which win).
        perk = unused(offense_perks, K.ORBIT_BREAKAWAY, offensive_side, "half")
        if (
            completed and family is FootballCardFamily.SCREEN_PASS and perk is not None
            and not breakaway
        ):
            if self.rng.random() < perk.value("chance"):
                yards += perk.value("yards")
                fire(K.ORBIT_BREAKAWAY, offensive_side, perk.value("yards"))
        perk = unused(offense_perks, K.FALL_FORWARD, offensive_side, "drive")
        if (
            clean_run and family is FootballCardFamily.INSIDE_RUN and perk is not None
            and not wrecking and yards < perk.value("yards")
        ):
            yards = perk.value("yards")
            fire(K.FALL_FORWARD, offensive_side, yards)
        perk = perk_of(defense_perks, K.CONTAIN)
        if (
            completed and family is FootballCardFamily.SCREEN_PASS and perk is not None
            and FootballPosition.D_LINE in defense_slots and yards > perk.value("cap")
        ):
            yards = perk.value("cap")
            breakaway = False  # a capped breakaway reads as an ordinary play
            fire(K.CONTAIN, defensive_side, yards)
        perk = perk_of(defense_perks, K.DEEP_LOCK)
        if (
            completed and defense_family is FootballCardFamily.DEEP_PASS and perk is not None
            and FootballPosition.CORNERBACKS in defense_slots and yards > perk.value("cap")
        ):
            yards = perk.value("cap")
            breakaway = False
            fire(K.DEEP_LOCK, defensive_side, yards)
        # Angle Tackle: the last cap; a surviving breakaway is caught after N yards
        # (at the 1 when the goal line is that close).
        perk = unused(defense_perks, K.ANGLE_TACKLE, defensive_side, "half")
        if breakaway and perk is not None and yards > perk.value("yards"):
            before = min(yards, remaining)
            cap = perk.value("yards")
            yards = cap if remaining > cap else max(0.0, remaining - 1.0)
            breakaway = False
            fire(K.ANGLE_TACKLE, defensive_side, before - yards)

        # Step 6: spot. Offense first (one change at most), then the defense has the
        # last word.
        offense_spotted = False
        if grab:
            # Spectacular Grab's catch gains at least the line to gain.
            yards = max(yards, line_to_gain)
            offense_spotted = True
        elif completed:
            perk = unused(offense_perks, K.MOVE_THE_STICKS, offensive_side, "half")
            pylon = unused(offense_perks, K.PYLON_REACH, offensive_side, "game")
            if (
                perk is not None and family is FootballCardFamily.SCREEN_PASS
                and not goal_to_go and yards < line_to_gain
                and line_to_gain - yards <= perk.value("yards")
            ):
                yards = line_to_gain
                offense_spotted = True
                fire(K.MOVE_THE_STICKS, offensive_side)
            elif (
                pylon is not None and FootballPosition.WR in offense_slots
                and yards < remaining
                and pre.offense_field_position + yards >= GOAL_LINE_YARDS - pylon.value("yards")
            ):
                yards = remaining
                offense_spotted = True
                fire(K.PYLON_REACH, offensive_side)
        perk = unused(offense_perks, K.PUSH_THE_PILE, offensive_side, "half")
        if (
            not offense_spotted and perk is not None and not wrecking
            and pre.down >= 3 and pre.yards_to_go <= perk.value("distance")
            and (
                (clean_run and family in (FootballCardFamily.OPTION, FootballCardFamily.INSIDE_RUN))
                or (completed and family is FootballCardFamily.PA_PASS)
            )
            and yards < line_to_gain
        ):
            fire(K.PUSH_THE_PILE, offensive_side, line_to_gain - yards)
            yards = line_to_gain
        if not turnover and not incomplete:
            perk = unused(defense_perks, K.HOLD_THE_LINE, defensive_side, "half")
            last_line = unused(defense_perks, K.LAST_LINE, defensive_side, "game")
            if (
                perk is not None and pre.down >= 3
                and line_to_gain <= yards < remaining
                and yards - line_to_gain < perk.value("margin")
            ):
                yards = line_to_gain - perk.value("short")
                fire(K.HOLD_THE_LINE, defensive_side)
            elif (
                last_line is not None and yards >= remaining
                and remaining >= last_line.value("distance")
            ):
                yards = remaining - 1.0
                fire(K.LAST_LINE, defensive_side)

        perk_effects = list(_play_perk_effect_messages(
            estimate,
            play,
            incomplete=incomplete,
            turnover=turnover,
        ))

        # Step 7: clock. Card time x coach multiplier, Hurry-Up cap, added seconds.
        offense_upgrades = (
            pre.team_a_coach_upgrades
            if offensive_side is FootballTeamSide.TEAM_A
            else pre.team_b_coach_upgrades
        )
        if incomplete:
            clock_cost = INCOMPLETE_PASS_CLOCK_SECONDS
        else:
            clock_cost = adjusted_offensive_play_clock_seconds(
                play_definition.clock_seconds, offense_upgrades,
            )
            offense_score, defense_score = (
                (pre.team_a_score, pre.team_b_score)
                if offensive_side is FootballTeamSide.TEAM_A
                else (pre.team_b_score, pre.team_a_score)
            )
            perk = perk_of(offense_perks, K.HURRY_UP_CAPTAIN)
            if (
                perk is not None and completed
                and pre.period <= 2 and pre.game_clock_seconds <= perk.value("window_seconds")
                and clock_cost > perk.value("seconds")
            ):
                clock_cost = int(perk.value("seconds"))
                fire(K.HURRY_UP_CAPTAIN, offensive_side, clock_cost)
            perk = perk_of(offense_perks, K.FOUR_MINUTE_DRILL)
            if (
                perk is not None and clean_run and family is FootballCardFamily.INSIDE_RUN
                and pre.period == 2 and offense_score > defense_score
            ):
                clock_cost += int(perk.value("seconds"))
                fire(K.FOUR_MINUTE_DRILL, offensive_side, perk.value("seconds"))
            perk = perk_of(defense_perks, K.KEEP_IT_INBOUNDS)
            if perk is not None and completed and pre.period == 2 and defense_score > offense_score:
                clock_cost += int(perk.value("seconds"))
                fire(K.KEEP_IT_INBOUNDS, defensive_side, perk.value("seconds"))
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
                if play in _PASS_PLAYS
                else 0.0
            )
            if return_yards:
                perk_effects.append("Ball-Hawk: +10 interception return yards")
            if (
                turnover_type is FootballTurnoverType.INTERCEPTION
                and unused(defense_perks, K.HOUSE_CALL, defensive_side, "game")
            ):
                # House Call: the first interception of the game is returned all the way.
                fire(K.HOUSE_CALL, defensive_side, GOAL_LINE_YARDS - (100.0 - new_position))
                return_yards = GOAL_LINE_YARDS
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

        # Step 8: cards. The played card cycles (Outlet Repeat keeps it), then
        # offensive card perks, then defensive ones, then the end-of-drive trim.
        takeaway = turnover or turnover_on_downs
        perk = unused(offense_perks, K.OUTLET_REPEAT, offensive_side, "drive")
        if (
            perk is not None and selected_card is not None
            and family is FootballCardFamily.SCREEN_PASS and (first_down or touchdown)
        ):
            fire(K.OUTLET_REPEAT, offensive_side)
        else:
            self._cycle_played_card(offensive_side, offensive=True, card=selected_card)
        perk = unused(offense_perks, K.MESH_READ, offensive_side, "drive")
        if (
            perk is not None and clean_run and family is FootballCardFamily.TOSS_RUN
            and yards >= perk.value("yards")
        ):
            if self._pull_family_card(offensive_side, FootballCardFamily.PA_PASS):
                fire(K.MESH_READ, offensive_side, 1)
        perk = unused(offense_perks, K.OPTION_LEDGER, offensive_side, "game")
        if perk is not None:
            families = {snap.family for snap in history.drive_snaps(offensive_side)}
            if len(families) < perk.value("families") <= len(families | {family}):
                drawn = self._draw_cards(offensive_side, offensive=True, count=int(perk.value("cards")))
                if drawn:
                    fire(K.OPTION_LEDGER, offensive_side, drawn)
        perk = unused(offense_perks, K.RELEASE_READ, offensive_side, "drive")
        if (
            perk is not None and completed and family is FootballCardFamily.PA_PASS
            and yards >= perk.value("yards")
        ):
            if self._churn_random_card(defensive_side, offensive=False):
                fire(K.RELEASE_READ, offensive_side)
        perk = unused(offense_perks, K.TEMPO_READ, offensive_side, "drive")
        if perk is not None and first_down and family is FootballCardFamily.OPTION:
            drawn = self._draw_cards(offensive_side, offensive=True, count=int(perk.value("cards")))
            if drawn:
                fire(K.TEMPO_READ, offensive_side, drawn)
        if completed and family is FootballCardFamily.PA_PASS and unused(
            offense_perks, K.SCREEN_WALL, offensive_side, "drive"
        ):
            fire(K.SCREEN_WALL, offensive_side)
        if (
            pre.down == 3 and not first_down and not touchdown and not takeaway
            and not points_scored
            and unused(defense_perks, K.COLLAPSE, defensive_side, "drive")
        ):
            if self._churn_random_card(offensive_side, offensive=True):
                fire(K.COLLAPSE, defensive_side)
        if (
            incomplete and family is FootballCardFamily.SCREEN_PASS
            and FootballPosition.CORNERBACKS in defense_slots
            and unused(defense_perks, K.BRACKET, defensive_side, "game")
        ):
            if self._churn_random_card(offensive_side, offensive=True, replace_card=False):
                fire(K.BRACKET, defensive_side)
        perk = unused(defense_perks, K.FIT_AND_SHED, defensive_side, "drive")
        if (
            perk is not None and not turnover and not touchdown
            and (incomplete or yards <= perk.value("yards"))
            and FootballPosition.LINEBACKERS in defense_slots
        ):
            drawn = self._draw_cards(defensive_side, offensive=False, count=int(perk.value("cards")))
            if drawn:
                fire(K.FIT_AND_SHED, defensive_side, drawn)
        if (
            first_down and family in RUN_FAMILIES
            and unused(defense_perks, K.CAPTAINS_ADJUSTMENT, defensive_side, "drive")
        ):
            fire(K.CAPTAINS_ADJUSTMENT, defensive_side)
        perk = perk_of(defense_perks, K.SUDDEN_CHANGE)
        if perk is not None and takeaway:
            drawn = self._draw_cards(defensive_side, offensive=True, count=int(perk.value("cards")))
            if drawn:
                fire(K.SUDDEN_CHANGE, defensive_side, drawn)
        if drive_ended:
            activations.extend(self._end_drive(
                offensive_side, scheme, touchdown_scored=False,
                redeal=_redeals_hands(previous_period, next_state.period),
                challengeable=turnover or turnover_on_downs,
            ))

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
        self._offer_green_dog(
            pre, defensive_side, converted=pre.down >= 3 and first_down,
            previous_period=previous_period,
        )
        return self._finish_play_action(
            self.state,
            offensive_side,
            selected_card,
            previous_period=previous_period,
            challengeable=result.turnover or result.turnover_on_downs,
        )
