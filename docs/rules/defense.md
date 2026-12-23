# Defense: calls, secrecy, rival habits

Code: `football_perk_context.py` (`scheme_keyed_defense`), `football_habits.py`,
`football_ai_defense.py`, `football_simulator.py` (`reset_defense`). Spec for habits: [strategy-proposal.md](../strategy-proposal.md) §2.

## Calling a defense

* The user chooses one defensive scheme at the start of each defensive drive; it
  stays active for the drive.
* One perk exception: Read Keys (L4) shows its owner the rival's offensive hand while
  choosing a scheme. (Green Dog, which swapped the call after a rival conversion, was
  removed in plan step 22G; matches saved before it keep their old swap events.)
* One card exception (plan step 22E): while the rival's Tires call is in
  force, the human's own energy bars show its real extra drain (and YDS LIVE uses those
  bars, like any lost energy). Nothing else hints at it, and since there is one Tires
  call per family, it never reveals which play the call stops
  ([energy.md](energy.md)).

## The call is secret from the offense

The human never sees the AI's call or its family: not on the field, the strip, the
hand, the Play Log, or in replays.

* Strip: "<RIVAL> SET THEIR DEFENSE" / "THEIR SCHEME IS HIDDEN". An old save's AI
  Green Dog swap says only that the rival changed its defense.
* Card upgrades (plan step 22G): a rival call's Power or No-Tire Upgrade counts only at
  resolution (and in its own energy). Nothing shows or hints at it: blind estimates
  (YDS LIVE, every AI offensive choice) never read the call in force or its copy, and
  the rival's defenders' energy stays hidden ([cards-and-hands.md](cards-and-hands.md)).
* Hand: no STOPPED mark; a play's hover box ends "Rival call: secret".
* A hidden perk leaves no badge, gap, "1/2" count, or change in timing in the box under the
  field, and the plate's words and color never hint at it (`Outcome` is built from
  `shown_perks` alone). A play whose only perk is hidden lasts 1 second in a
  replay and has no perk line on its plate or under the TOUCHDOWN! banner; beside a visible
  perk it changes neither the time, the order, nor the turns. `tests/test_match_popups.py`
  and `tests/test_rival_drive_popups.py` compare the pictures with and without.
* Perk callouts and Play Log entries whose firing depends on the AI's call are
  hidden, though the perks still work: the AI's call-keyed defensive perks (those
  that read which defenders the call uses included: Fresh Legs, Inspire, Sideline
  Help), the human's Screen Wall standing effect, and the coach perks Coverage,
  Pressure / Blitz, and Run Stop. `scheme_keyed_defense` classifies them. The
  human's own defensive perks show.
* Whether the AI's call stopped the human's play stays secret: a sack shows only as
  a loss, never "SACKED" or "STOPPED".
* The human's snaps and two-point tries get no WHY reason, and the game never judges
  a matchup for the player (no "outmatched" text).

The human does see:

* their own call, its "STOPS X" label, every stop the AI runs into, and the scouting
  line (the rival's most-owned offensive family from its whole deck, never its
  hand);
* for a rival snap their own call stopped, the WHY reason "RAN INTO YOUR CALL" at
  the end of the strip detail and Play Log line (`why_line` in
  `football_match_events.py`);
* with Read Keys (L4), the deliberate exception, the rival's offensive hand;
* their own bars, which show a rival Tires call's extra drain (the one card
  exception above).

## Special calls (plan step 22D)

The six plain calls: Edge Force (stops Toss Run), QB Spy (Option), Run Fit (Inside Run),
Screen Read (Screen), Play-Action Read (Play-Action), Deep Coverage (Deep). A special
call has its plain call's name, contributors, stops, and energy cost, plus one effect
shown as a variant symbol. Two Uncommon ones per family (`football_card_effects.py`):

| Effect | Variant | Rule |
|---|---|---|
| Strong early | 1ST 3 SNAPS | Both players +3 power on the rival's first three snaps of the drive |
| 3rd down | 3RD & 4TH DOWN | Both players +3 power on 3rd and 4th down |

* Tries are not snaps: neither effect applies on a two-point try. The snap count is
  the offense's non-reversed snaps of the drive (`perk_history`), so Hard's mid-drive
  change keeps counting. A stopped play's defense multiplier
  (×1.12) applies after the +3.
* Applied only with the real call: resolution, and the defense's own reasoning (Hard's
  matchup score). The blind estimate leaves it out, so YDS LIVE and every AI
  offensive choice are unchanged by it.
* Secret: the effect adds no perk activation, so no callout, strip text, Play Log
  line, replay, or tooltip hint shows it; the human never learns whether a rival
  call's effect fired. `scheme_keyed_card_effect` in `football_perk_context.py`
  classes both effects as revealing the call. Variants show only on the human's own calls.

## More special calls (plan step 22E)

Four more per family stopped. Counts are the
rival offense's non-reversed snaps of the drive (`perk_history`, so Hard's change keeps
counting), rebuilt from events; nothing is saved. Tries count for
nothing: they add no count, reset nothing, and get no bonus.

| Effect | Rarity | Variant | Rule |
|---|---|---|---|
| Punishes repeats | Uncommon | REPEATS | The rival's play gets −4 yards when it is the same family as their previous snap this drive; every repeat in a row (2nd, 3rd, 4th...) gets −4 |
| Stays up | Rare | STAYS UP +N | Both players +1 power per rival snap this drive since their last first down (or the drive's start), up to +5; a rival first down resets it to 0 |
| Stronger when they convert | Rare | 1ST DOWNS +N | Both players +1 power per rival first down this drive, no cap |
| Tires the rival | Very Rare | TIRES | While it is the call in force, the rival's two contributors lose 1½ bars a snap instead of 1, never below 1 bar |

* A first down is a snap that reaches the line to gain without a turnover or touchdown
  (`FootballSnapRecord.first_down`).
* Applied only with the real call, like 22D's (resolution and the defense's own
  reasoning); the blind estimate leaves them out. Their effects add no perk activation,
  so no callout, strip text, Play Log line, replay, or tooltip hint shows them, and all
  four are in `SCHEME_KEYED_CARD_EFFECTS`. The one exception is the Tires drain on the
  human's own bars (above).

## The rival learns the human's habits (save format 10)

Every AI defense picks its drive-start call from its hand by blending two things:
the down-and-distance guess (`_situation_score`) and the offense's last 6 snaps this
game (`football_habits.py`: `recent_families`, smoothed `habit_shares`,
`blend_guess`). Two-point tries, kicks, and bonus cards do not count. It is rebuilt
from events; nothing is saved.

* `HABIT_WEIGHTS`: Easy 0.25, Standard 0.60, Hard 0.90.
* Easy picks at random, weighted by its guess + 0.15. Standard takes the highest
  guess. Hard keeps its matchup score (`_hard_defensive_scheme_score`) with the
  down-and-distance term replaced by the guess, scaled to the same size.
* Read Keys limits the guess to the families in the revealed hand.

Only a Hard AI may change its call mid-drive, once per drive, right after an
offensive snap that leaves the human on a new first down (`defense_reset_allowed`,
`FootballAI.choose_defense_reset`, `FootballMatchSimulator.reset_defense`, called by
the controller before the human's next choice).

* The chosen hand card and the call in force (which must be in the discard pile)
  swap places, so no count changes and nothing draws.
* It is recorded only as `defense_reset` (card id, copy id) on that snap's event,
  never as an event of its own.

Nothing about habits or a change is shown to the human: no hints, warnings, or tags;
YDS LIVE and the scouting line are unchanged. A later tutorial will teach it.
