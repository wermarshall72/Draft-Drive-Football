# Defense: calls, secrecy, rival habits

Code: `football_perk_context.py` (`scheme_keyed_defense`), `football_habits.py`,
`football_ai_defense.py`, `football_simulator.py` (`reset_defense`).

## Calls (plan step 24A)

* Four calls: Inside Run Defense, Outside Run Defense, Short Pass Defense, Deep Pass Defense. Each has one
  lead: D-line, linebackers, cornerbacks, or safeties (16 plain calls, ids like
  `stop_deep_pass_s`). Only the lead's power, Big Play, upgrades, and energy count, against
  the play's lead.
* The exact play is a big stop, the other play of the same type a small stop, and the other
  type is open ([plays.md](plays.md)).
* The starting defense: Inside Run (D-line, linebackers), Outside Run (cornerbacks,
  safeties), Short Pass (linebackers, cornerbacks), Deep Pass (D-line, safeties).

## Calling a defense

* The user chooses one defensive scheme at the start of each defensive drive; it
  stays active for the drive.
* Two perk exceptions (plan step 25), because their effects can't be hidden. Neither ever shows the
  perk's or a player's name:
  * **Bruiser** drains the human's own energy bars (1 more bar for each play's lead), which are
    always real, like Tires below.
  * **Pickpocket** takes a card from the human's hand after a 3rd-down stop. The box and Play Log
    say only "YOU DISCARD A CARD" (`PICKPOCKET_NOTE`).
* One card exception (plan step 22E): while the rival's Tires call is in
  force, the human's own energy bars show its real extra drain (and YDS LIVE uses those
  bars, like any lost energy). Nothing else hints at it, and since a Tires
  call can stop any play, it never reveals which one
  ([energy.md](energy.md)).

## The call is secret from the offense

The human never sees the AI's call or its family: not on the field, the strip, the
hand, the Play Log, or in replays.

* Strip: "<RIVAL> SET THEIR DEFENSE" / "THEIR SCHEME IS HIDDEN".
* Card upgrades (plan step 22G): a rival call's Power or No-Tire Upgrade counts only at
  resolution (and in its own energy). Nothing shows or hints at it: blind estimates
  (YDS LIVE, every AI offensive choice) never read the call in force or its copy, and
  the rival's defenders' energy stays hidden ([cards-and-hands.md](cards-and-hands.md)).
* A defense's description, everywhere it shows: "Stops Deep Pass. Slows Short Pass."
* Hand: no STOPPED mark; a play's hover box ends "Rival call: secret".
* A hidden perk leaves no badge, gap, "1/2" count, or change in timing in the box under the
  field, and the plate's words and color never hint at it (`Outcome` is built from
  `shown_perks` alone). A play with nothing else to show lasts 1 second in a
  replay and has no perk line on its plate or under the TOUCHDOWN! banner; beside a visible
  perk it changes neither the time, the order, nor the turns. `tests/test_match_popups.py`
  and `tests/test_rival_drive_popups.py` compare the pictures with and without;
  `tests/test_secret_pictures.py` draws one snap under eight calls, every play and every lead
  with two perks each, and wants the same pixels every time.
* **Every rival defense perk is secret**, since each works only for the player leading the call:
  no callout, badge, plate line, Play Log entry, hover box, preview, or replay timing names one or
  hints that it worked, though it still does. `scheme_keyed_defense` classes all ten as call-keyed.
  The human's own defense perks show, and so do a rival's offense perks.
* **A rival defender never shows a perk's head** (plan step 30): every one, Transfer or not, wears the
  same plain helmet (`rival_look`), with no star or stripe. The rival's offense shows its heads and
  helmets. `tests/test_secret_pictures.py` changes the defenders' perks and Transfers and compares every
  picture of a snap.
* **A rival's Same Defense and New Defense coaches are secret** (plan steps 26 and 28): seeing one work
  would say whether they repeated or changed their call. Both show only as "SECRET", with "Their
  defense coach is secret."; nothing records that one worked, and every blind estimate leaves them
  out; only the real play uses them. A rival's other coaches are named
  ([match-screen.md](match-screen.md#the-rivals-coaches)) and count in previews: they work whatever the call,
  so they say nothing about it. `tests/test_secret_pictures.py` swaps the two and turns their rules off
  and on, and wants the same pixels.
* **A rival's Film Loop and Disguise are secret** (plan step 29) for the same reason, and so are its Ball
  Hunter, Same Defense, New Defense, and Goal Line calls: never named, hinted at, recorded, or shown, and in no
  preview, blind estimate, or AI offensive choice (`SECRET_COACH_KINDS`). A rival's assistant coaches are
  shown nowhere at all. The other new coaches read only what both teams know (hand sizes, the snaps, first
  downs, takeaways, the lead's bars), so previews count them. `tests/test_secret_pictures.py` turns the
  two coaches and the four calls on and off and wants the same pixels.
* **What defense a rival built is secret** (plan step 32). Its plan may go almost all in on one play; the human may
  learn that only from the results. The human's yards never depend on the rival's defense deck or on its assistant
  coaches against only runs or only passes ([plays.md](plays.md#estimates-are-blind-for-the-offense)).
  `tests/test_rival_plans.py` builds two different defenses and wants the same pixels.
* **A rival defender's Big Play is secret** (plan step 29): every estimate and AI offensive choice counts
  an average defender (6%), and a loss, sack, or takeaway it caused looks exactly like any other. The
  human's own defender gets a "WRECKED IT" note ([match-screen.md](match-screen.md)); the event's
  `wrecked` is never shown for a rival's. `tests/test_secret_pictures.py` draws the choice, a loss, and
  a takeaway at 0%, 6%, and 40%, and wants the same pixels.
* Whether the AI's call gave a big stop, a small stop, or nothing stays secret: a sack shows
  only as a loss, never "SACKED", "STOPPED", or "SLOWED". Neither words, colors, timing, energy, the
  Play Log, nor replays differ.
* The human's snaps and two-point tries get no WHY reason, and the game never judges
  a matchup for the player (no "outmatched" text).

* **No tag hints at it** (plan step 31B): a rival's lines are only its named coaches' and offense perks',
  from your side ("YOUR RUN: -1 yard"), on the right team's ball; `head_coach_line` and `perk_line` refuse the secret ones. On your own
  defense a RIVAL RUN, RIVAL PASS, or RIVAL REPEAT tag stays gray until the rival's play is known.

The human does see:

* their own call and every stop the AI runs into;
* for a rival snap, what their own call did: STOPPED for a big stop, SLOWED for a small
  one, nothing when it was open (`STOP_WORDS`), with the play's symbol beside their own shield, at the end of the strip detail and Play Log line (`why_line` in
  `football_match_events.py`);
* their own bars, which show a rival Bruiser's or Tires call's extra drain, and the card a
  Pickpocket takes (the exceptions above).

## Special calls (plan step 22D)

A special call has its plain call's name, lead, stops, and energy cost, plus one effect shown
as a variant symbol. Any call with any lead can have each one. Two are Uncommon
(`football_card_effects.py`):

| Effect | Variant | Rule |
|---|---|---|
| Strong early | 1ST 3 SNAPS | The lead has +3 power on the rival's first three snaps of the drive |
| 3rd down | 3RD & 4TH DOWN | The lead has +3 power on 3rd and 4th down |

* Tries are not snaps: neither effect applies on a two-point try. The snap count is
  the offense's non-reversed snaps of the drive (`perk_history`), so Hard's mid-drive
  change keeps counting.
* Applied only with the real call, at resolution. The blind estimate leaves it out, so YDS LIVE and every AI
  offensive choice are unchanged by it.
* Secret: the effect adds no perk activation, so no callout, strip text, Play Log
  line, replay, or tooltip hint shows it; the human never learns whether a rival
  call's effect fired. `scheme_keyed_card_effect` in `football_perk_context.py`
  classes both effects as revealing the call. Variants show only on the human's own calls.

## More special calls (plan step 22E)

Eight more, for any call. Counts are the
rival offense's non-reversed snaps of the drive (`perk_history`, so Hard's change keeps
counting), rebuilt from events; nothing is saved. Tries count for
nothing: they add no count, reset nothing, and get no bonus.

| Effect | Rarity | Variant | Rule |
|---|---|---|---|
| Punishes repeats | Uncommon | REPEATS | The rival's play gets −4 yards when it is the same play as their previous snap this drive, whoever led it; every repeat in a row (2nd, 3rd, 4th...) gets −4 |
| Stays up | Rare | STAYS UP +N | The lead has +1 power per rival snap this drive since their last first down (or the drive's start), up to +5; a rival first down resets it to 0 |
| Stronger when they convert | Rare | 1ST DOWNS +N | The lead has +1 power per rival first down this drive, no cap |
| Tires the rival | Very Rare | TIRES | While it is the call in force, the lead of the rival's play loses 1 extra energy a snap (2 bars, not 1), never below 1 bar |

| Ball hunter | Rare | BALL HUNTER | +1 percentage point of turnover chance, inside the 6-point limit it shares with Takeaways and Ball Hawk |
| Same call | Uncommon | SAME DEFENSE | Rival plays gain 2 yards less when your call on your last defensive drive this game stopped the same play |
| New call | Uncommon | NEW DEFENSE | Rival plays gain 2 yards less when it stopped a different play. Nothing on your first defensive drive |
| Goal line | Uncommon | GOAL LINE | Rival plays that start 30 yards or fewer from your goal line gain 3 yards less |

* The last four are plan step 29's. A play is the same whoever leads it.
* A first down is a snap that reaches the line to gain without a turnover or touchdown
  (`FootballSnapRecord.first_down`).
* Applied only with the real call, like 22D's; the blind estimate leaves them out. Their effects add no perk activation,
  so no callout, strip text, Play Log line, replay, or tooltip hint shows them, and all
  four are in `SCHEME_KEYED_CARD_EFFECTS`. The one exception is the Tires drain on the
  human's own bars (above).

## The rival learns the human's habits

Every AI defense picks its call at random from its hand, one weighted draw on its own stream
(`call_weights`, `recent_families` in `football_habits.py`):

* Part of the weight leans toward the offense's last 6 snaps this game (`HABIT_LEANS`: 25% on
  Easy, 50% on Standard, 75% on Hard). A call is worth how often it would have been a big stop,
  plus half of how often a small stop. The rest of the weight is even.
* So every call in the hand always has a real chance. **No difficulty ever just takes its best
  guess**: that would sink run-heavy, pass-heavy, and one-play decks
  ([four-play-fairness.md](../four-play-fairness.md)).
* Nothing else matters to the choice: not the down, leads, energy, or a call's special effect.
  Tries, kicks, and bonus cards do not count as snaps. It is rebuilt from events; nothing is
  saved.

Only a Hard AI may change its call mid-drive, once per drive, right after an
offensive snap that leaves the human on a new first down (`defense_reset_allowed`,
`FootballAI.choose_defense_reset`, `FootballMatchSimulator.reset_defense`, called by
the controller before the human's next choice).

* One draw with the same weights among the call in force and the hand; if the call in force
  comes up, nothing changes.
* The chosen hand card and the call in force (which must be in the discard pile)
  swap places, so no count changes and nothing draws.
* It is recorded only as `defense_reset` (card id, copy id) on that snap's event,
  never as an event of its own.

Nothing about habits or a change is shown to the human: no hints, warnings, or tags;
YDS LIVE is unchanged. A later tutorial will teach it.
