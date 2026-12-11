# Defense: calls, secrecy, rival habits

Code: `football_perk_context.py` (`scheme_keyed_defense`), `football_habits.py`,
`football_ai_defense.py`, `football_simulator.py` (`reset_defense`,
`resolve_green_dog`). Spec for habits: [strategy-proposal.md](../strategy-proposal.md) §2.

## Calling a defense

* The user chooses one defensive scheme at the start of each defensive drive; it
  stays active for the drive.
* Two perk exceptions. Read Keys (L4) shows its owner the rival's offensive hand
  while choosing a scheme. Green Dog (L6) lets its owner swap the active scheme once
  per game after a rival 3rd/4th-down conversion.

## The call is secret from the offense

The human never sees the AI's call or its family: not on the field, the strip, the
hand, the Play Log, or in replays.

* Strip: "<RIVAL> SET THEIR DEFENSE" / "THEIR SCHEME IS HIDDEN". An AI Green Dog swap
  says only that the rival changed its defense.
* Hand: no STOPPED tag; the card tooltip ends "Rival call: secret".
* Perk callouts and Play Log entries whose firing depends on the AI's call are
  hidden, though the perks still work: the AI's call-keyed defensive perks, the
  human's Silent Count and Screen Wall's standing effect, and the coach perks
  Coverage, Pressure / Blitz, and Run Stop. `scheme_keyed_defense` classifies them.
  Hot Route's callout reads "SWAPPED A CARD".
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
* with Read Keys (L4), the deliberate exception, the rival's offensive hand.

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
YDS LIVE and the scouting line are unchanged. A later tutorial will teach it. Green
Dog's rule and the AI's Green Dog choice are unchanged.
