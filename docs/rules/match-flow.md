# Match flow: clock, warning, coin toss, overtime

Code: `football_clock.py`, `football_match_flow.py`, `football_simulator.py`,
`football_conversions.py`. Popups: `football_two_minute.py`,
`football_coin_toss.py` (both in `src/ui/`).

## Drives and halves

* Drives use football downs and first downs, not a fixed number of plays.
* Regulation is two 720-second (12-minute) periods. A match saved with the old
  900-second halves keeps its clock; its next period starts at 720.
* Halftime ends the drive (what perks count over a drive starts again), and hands are redealt. A touchdown conversion pending at the end
  of the half still resolves first.
* Period 2 opens with a kickoff by the team that received the opening kickoff
  (`FootballMatchState.opening_possession`, set by the opening coin toss).

## Clock

* Every clock subtraction goes through `run_clock` / `clock_used` in
  `football_clock.py`.
* Time used:

  | Action | Clock |
  |---|---|
  | Offensive card | its definition's duration |
  | Incomplete pass | 5 s |
  | Turnover | the played card's duration |
  | Punt, kickoff | 10 s |
  | Field goal | 5 s |
  | Bonus card | 10 s |
  | Conversion | untimed |
  | Any other action without a duration | none |

* Overtime has no clock. `run_clock` leaves it alone in periods 3+ (each holds the
  nominal `OVERTIME_PERIOD_SECONDS`, 240, which never runs), so plays,
  incompletions, bonus cards, and kicks take no time there, there is no two-minute
  warning, Clock Killer never works, and coach clock upgrades do nothing.

## Two-minute warning

Nothing is saved. `is_two_minute_warning(event)` derives it: regulation, ended at
120, used clock.

* In a regulation half, the first clock-using action (snap, incompletion,
  turnover, early or fourth-down kick, kickoff, bonus card) that starts above 2:00
  and would end at or below it stops at exactly 120 s
  (`TWO_MINUTE_WARNING_SECONDS`). So it never ends the half. Nothing else about
  the action changes; its event's `clock_seconds_used` is the time really taken.
* Once the clock is at 2:00 nothing can start above it, so it happens once per
  half. Never in overtime or on untimed conversions.
* Coach clock upgrades and Hurry-Up Captain apply first. Hurry-Up Captain's
  "final 3:00" window is unchanged.
* The match screen shows the "2:00 WARNING" popup, styled like the rarity-unlock
  popup: the title, "2:00 LEFT IN THE 1ST HALF", one OK. Enter, Space, Esc, or a
  click outside closes it. It blocks input, PAUSE included.
* It shows on offense or defense: after the human's own play once its result
  is fully open (`RESULT_SHOWN_MS`, 0.8 s: the plate, or a touchdown banner's last
  letter), or mid-replay (`MatchPlayback.warnings`). Mid-replay, the replay pauses
  right after that event; SKIP stops there first, then at the drive result box.
* A run saved while it is open shows it again (`pending_warning`: the last warning
  with no human choice recorded after it). Return to Menu keeps it owed. An
  uninterrupted run shows each once.

## Clock notes

When a snap, kick, or bonus card uses less clock than usual, the strip detail and
the Play Log line add `clock_note` after the detail and before any period end:

* "5 S · INCOMPLETE", "8 S · HURRY-UP", "CLOCK STOPPED AT 2:00", or "CLOCK RAN OUT".
* For both teams. None depends on the defense call; none in overtime.
* `full_clock_seconds` mirrors the engine's clock step.
* A cut-short bonus card shows its real seconds.
* When the box has little room, the team's name goes first, then that clock reason; the
  period end stays longest (`Outcome.tail`).

## Tries after a touchdown

* A two-point attempt uses a legal card in the acting team's current hand (the
  basic-run fallback when empty) and cycles that card.
* After a defensive conversion return, the original touchdown team kicks.

## Coin toss (save format 11)

* Every match, playoffs included, starts awaiting
  `FootballAwaitedAction.COIN_TOSS`. The human (Team A) calls heads or tails
  (`FootballCoinTossAction.CALL_HEADS` / `CALL_TAILS`, controller
  `call_coin_toss`).
* The coin comes from the simulator's own saved `_toss_rng`, seeded from the match
  seed, so the play RNG never moves. The call event records `toss_result` and
  `toss_winner`.
* The winner then chooses (`TOSS_CHOICE`; controller `choose_toss` when the human
  won): RECEIVE (take the opening kickoff) or KICK (receive to start the second
  half). That sets `opening_possession`. The opening drive starts at the
  receiver's 25.
* A winning rival chooses at once, 50/50 on its own AI decision stream
  (`FootballAI.choose_toss_choice`), never the match RNG.
* The toss reveals nothing about defense calls.

The popup, drawn over the field in the 2:00 WARNING style (`draw_alert_frame`, the
popups' kit panel):

* COIN TOSS with HEADS / TAILS (also H / T, arrows, Enter).
* A spinning pixel coin (stepped frames) for about 1.5 s (`SPIN_MS`); a click, Enter,
  or Space skips it.
* Then "HEADS · YOU WON THE TOSS" with RECEIVE / KICK OFF, or "TAILS · <RIVAL> WON
  THE TOSS" with "<RIVAL> WILL RECEIVE" / "WILL KICK OFF" and one button: KICKOFF when
  you kick off next, RETURN when they do (CONTINUE before overtime, which has no kickoff).
* Esc opens the pause menu. The popup takes every input while shown, and waits for
  any replay or drive box first. First-time tips wait behind it.
* Everything shown is derived from the events (`toss_view`, `pending_toss`): a run
  saved mid-toss shows the popup again with the same outcome, without the spin.
* Toss events and defense calls are shown at once, never replayed (`is_quiet`).
* The strip and Play Log say "COIN TOSS · HEADS", "<TEAM> CALLED TAILS · <WINNER>
  WON THE TOSS", "<WINNER> WILL RECEIVE".

## College overtime

* A match tied after regulation moves to period 3 (overtime round 1) and awaits its
  own coin toss (same popup; the human calls). The winner picks OFFENSE_FIRST or
  DEFENSE_FIRST; the AI always picks DEFENSE_FIRST.
* Each round (period 3, 4, ...: round = period − 2) gives each team one drive, 1st
  and 10 at the opponent's 25 (`OVERTIME_START_YARDS`), with no kickoff.
* Round 1 follows the toss choice; the order reverses every round
  (`overtime_first_offense`, `overtime_round_offense`,
  `overtime_possession_number`, all derived from the events).
* A drive ends on a touchdown (then its normal try), a field goal attempt made or
  missed, a turnover, a failed fourth down, or a punt (allowed; scores nothing).
  Early kicks work as usual. The AI's overtime choices are in [kicks.md](kicks.md).
* `_overtime_after_drive` then hands the ball to the round's second team or, after
  both drives, ends the game when someone leads or starts the next round
  (period + 1).
* The round's second team taking the lead ends the game at once, with no try after
  a go-ahead touchdown (`_overtime_second_team_leads`). A touchdown against the
  human never ends the game before the human's drive that round.
* A defensive score ends the game at once and the defense wins, even on the round's
  first drive: an interception or fumble return touchdown, a blocked kick returned
  for a touchdown, or a safety.
* Every round starts like a new half: all four decks are reshuffled and redealt to
  three and two, and the once-per-half bonus-card limit
  refreshes (`half_of(period)` is the period, so each round is its own half).
  Bounty Hunter's cap stays per game. Short Field and Breathing Room never move an
  overtime start.
* A Challenge works on overtime plays like any other, except when the play ended
  the round or the game (the period-change rule).
* AI-vs-AI bracket games stay decided by the bracket RNG.
  `scripts/measure_football_balance.py`'s `_play_out` lets the AI call and choose
  every toss.

On screen:

* The scoreboard shows "OT1" / "OT2" and "1ST POSSESSION" / "2ND POSSESSION"
  instead of the clock. Hand cards show "—" in the clock cell (the hover box says "No
  clock in overtime"). The Play Log's time column shows the round. No clock note or
  bonus-card seconds appear.
* Each round opens with a field banner, "OVERTIME · ROUND 2 · YOU'RE ON OFFENSE
  FIRST" (`round_banner`); round 1's shows after the toss choice.
* The Play Log groups rows under "OVERTIME · ROUND N".
* The playtest log, if on, records each toss (`toss_summary`) and round
  (`overtime_rounds`) in the match summary.
