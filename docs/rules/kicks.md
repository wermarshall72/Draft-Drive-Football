# Kicks and Challenge

Code: `football_kicking.py`, `football_ai_kicking.py`, `football_bonus_cards.py`
(Challenge), `src/ui/football_match_kick.py`.

## Field-goal odds

Odds follow the distance table through 67 yards (10%), then fall linearly to 0% at 77
yards (`FIELD_GOAL_MAX_DISTANCE`) and stay 0. Bonuses add on top inside that range,
but nothing makes a kick past 77 yards.

## Blocked kicks

* Blocked punts and field goals resolve automatic recovery and return outcomes,
  including a possible defensive return touchdown and conversion.
* Kicking-team recoveries are modeled at or behind the original line of scrimmage.
  They occur on fourth down and no forward recovery is simulated, so they are
  turnovers on downs at the mirrored recovery spot, not automatic first downs.
* A blocked early kick the kicking team recovers follows the same rule whatever the
  down: the opponent takes over at the mirrored recovery spot.

## Special Teams Coach

The one kicking coach (plan step 22K): +5 yards on its team's punt and kickoff returns (one
that doesn't score stops a yard short of the goal line), +5 percentage points on field goals
(up to 100%; extra points unchanged), and its punts and field goals are blocked 25% less
often.

## 4th Down head coach

+5 percentage points on its team's field goals within the normal distance limit (never past 77 yards,
extra points unchanged) and 5 yards on its punts, early kicks included. It stacks with the Special
Teams Coach.

## Early kicks (downs 1-3)

* While the human chooses an offensive play, a small KICK button on the outcome strip
  (or K) opens a dropdown: PUNT and "KICK FG · N YDS · P%" (the live distance and make
  chance with every bonus).
* Picking one opens a YES/NO popup: "Are you sure you want to Punt?" / "Are you sure
  you want to Kick FG?". NO, Esc, or a click outside spends nothing.
* Fourth down keeps its one-click GO FOR IT / PUNT / FIELD GOAL buttons.
* `FootballMatchSimulator.resolve_early_kick` (controller `choose_early_kick`) runs the
  fourth-down kick code, so distance, odds, blocks (Kick Rush, Special Teams Coach),
  returns, clocks (punt 10 s, field goal 5 s), scoring, and the kickoff after a made
  field goal are identical. Field goals may be tried from any distance.
* The kick ends the drive: the normal end-of-drive hand reset, and no card is played.
* Its event records `kick_down` (save format 6); the strip and Play Log say "PUNT ON
  2ND DOWN" / "ON 3RD DOWN".
* Fourth-down perks (Clutch, and the paused Option / Spread) do not apply, and it reveals nothing
  about the rival's call.

## AI kicking (every difficulty, no random draws)

"Make chance" is `field_goal_success_probability_for_team` at the live spot. Reliable
is `AI_MIN_FIELD_GOAL_SUCCESS_PROBABILITY` (50%); a real chance is
`AI_REAL_FIELD_GOAL_CHANCE` (10%).

* The AI never punts early, and never punts in overtime.
* Its last chance in a regulation half is a snap whose clock could end the half
  (`_longest_snap_clock`): the clock left is at most the longest clock a play card in
  its own hand would use (the basic run's for an empty or bonus-only hand), after its
  coach clock upgrades and Hurry-Up Captain's pass cap, through `run_clock`. So a snap
  the 2:00 stop would halt never counts.
* There it kicks on any down (`FootballAI.wants_early_field_goal`,
  `_last_chance_field_goal`): on 1-3 through the early-kick path, checked before any
  bonus card, the forced one included, or at its 4th-down choice.
  * 2nd half: when tied or down 1-3 at a real chance; when leading only when reliable;
    never when down more than 3 (it plays on; its 4th-down rule goes for it in the last
    2:00).
  * 1st half: at any score when reliable.
* Overtime (`_situational_fourth_down`, by `overtime_possession_number`):
  * The round's first team goes for it on 4th and 4 or less in reliable range
    (`AI_OVERTIME_GO_FOR_IT_YARDS`), else kicks; out of reliable range it goes for it.
  * The second team kicks on 3rd down when tied and reliable, and on 4th down when tied
    or down 1-3 at `AI_OVERTIME_FIELD_GOAL_CHANCE` (30%) or better, else goes for it.
    Down 4 or more it never kicks.
* Elsewhere Easy keeps its random 4th-down choice, Standard and Hard
  `_choose_fourth_down`.
* `scripts/measure_football_balance.py --season` reports "missed last chances"
  (`missed_last_chance`).

## Challenge

A human-only bonus card; each copy once per half like every bonus card.

* It undoes the human's last offensive play, and also the human's own missed or blocked
  field goal or blocked punt (fourth-down or early kick; a blocked kick returned for a
  touchdown too, and the restore removes those points).
* Made field goals and normal punts cannot be challenged, and rival kicks never.
* After a challengeable kick the controller shows the usual CHALLENGE THE LAST PLAY?
  prompt when a Challenge card is in the offensive hand (a used copy never is), the
  period has not ended, clock remains, and a replacement card is drawable.
* Accepting restores the pre-kick down, distance, spot, and score, with the post-kick
  clock and card moves and the event history kept, and the human chooses again. Kicks
  play no card, so nothing is excluded from Challenge's replacement draw.
* The pending snapshot and the controller's `challenge_prompt` are saved.
