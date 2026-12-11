# Match screen and card faces

Code: `src/ui/football_match_*.py`, `football_card_faces.py`. Spec for card faces:
[card-energy-redesign-proposal.md](../card-energy-redesign-proposal.md) §1. Coin toss,
2:00 popup, clock notes: [match-flow.md](match-flow.md). What stays hidden:
[defense.md](defense.md). Presentation only: nothing here changes the engine or the save.

## Card faces (one look everywhere, `football_card_faces.py`)

* A band on top: RUN red, PASS blue, DEFENSE CALL in the color of the family it stops
  (DEFENSE on narrow cards), with a sword (offense) or shield (defense) where it fits;
  BONUS gold, SERVICE, FALLBACK.
* The name at the biggest size that fits: up to 3 lines, breaking only at spaces and the
  name's own hyphens (QUARTERBACK alone may break as QUARTER-BACK). It is fitted inside
  the thick selected frame on every card, so selecting a card never changes its name's
  font or line breaks.
* The family line only when the name doesn't say it, on two lines if needed; it gives way
  to a bigger name.
* The two positions centred, with energy bars in a match and a gold star on a row whose
  perk is ready (the perk text is in the tooltip).
* Yards / clock cells with no "~": the live hand says EST YDS and CLOCK at every width;
  the unused hand's printed numbers say BASE (one BASE under both cells when BASE YDS and
  BASE CLOCK can't fit), so they never pass for live estimates.
* A defense call shows STOPS + the whole family, never shortened: on one line when it
  fits, else two narrow lines under STOPS, else (the narrowest cards) three lines without
  STOPS, breaking inside a word only after its own hyphen ("PLAY-" / "ACTION" / "PASS").
* Small faces (piles, Read Keys, Green Dog) break names the same way as big ones.
* Card names are always plain text: a stat word inside one (Power Toss, Power Run) never
  gets its stat icon, wherever the name is drawn. `StatIconFont` skips catalog card names;
  stat descriptions keep their icons.
* Shop and Playbook borders keep the rarity color. The selected hand card has a yellow
  frame with a white top glint.
* There are no card pictures: piles, popups, inspect panels, and the Challenge strip
  button use the band, positions, and name.

## Yards are whole numbers in a match (display only)

* Hand cards (EST YDS and BASE), the hand tooltip ("~6 yds expected", keeping the
  "~"), and the strip / Play Log.
* `format_yards`: half up; losses half away from zero; a gain short of the line to gain
  rounds toward zero; one that reaches it shows at least the distance rounded up; 0 is "NO
  GAIN".
* The shop, Playbook, and inspect panels keep one decimal.

## Rival drives

* A rival drive replays, then stops before the possession change: the kickoff after its
  score, its punt, turnover, failed fourth down, or missed field goal.
* It shows a drive chart (one line-and-symbol row per play, no text) under a result box
  with the outcome, the score, and one button (KICKOFF, TAKE THE BALL, or CONTINUE). The
  button plays the possession change. One click per rival drive; Enter or Space presses
  it.
* SKIP TO END OF DRIVE (S) jumps to the box, never past it. A 2:00 warning inside the
  drive pauses the replay first.
* The box is skipped when a run is resumed.
* When the possession change is on the snap that also ends a period, the box keeps its
  headline, adds the period end to the detail ("INTERCEPTION · HALFTIME", "END OF
  REGULATION"), and its button matches what comes next: KICKOFF at halftime (the
  second-half kickoff; the team that received the opening kickoff kicks), CONTINUE into
  overtime (no kickoff) or at the end of the game; never TAKE THE BALL.
* Every rival drive box in overtime says CONTINUE; a round that ends tied adds "END OF
  OT1" to the detail.
* A drive that simply runs out the half also shows KICKOFF.
* The strip and Play Log add the same period end ("· HALFTIME") to the snap's detail line.

## Replays

* Multi-event updates replay one event per second, blocking input until done or skipped.
  A match's final events always replay before the result screen.
* The replay label counts only snaps and kicks. Hands, piles, and opponent counts are
  dimmed meanwhile, since they already show the post-replay decks.

* The drive chart covers every event since the drive began (so Green Dog splits are
  included) and stays until the human's next play.
* Between a score and its automatic kickoff the screen shows a kickoff-pending view, not
  the placeholder drive the simulator records.
* Play lines: run red, pass blue, other grey. The field shows only the human's own
  active defense call, and the scoreboard the rival's face-down hand counts, never
  identities.

## Hands

* Only the group for the current decision is selectable. Two-point tries use offensive
  play cards.
* Hands shrink, then scroll, to fit. Scrolling reveals a playable card once per decision.

## Perk tray

* A chip for every perk the human's roster carries, offense on the top row and defense
  below; limited perks have a status dot.
* Hover or focus shows a tooltip; click or Enter toggles a rules popup that takes keys and
  clicks until Esc, Enter, or a click outside closes it. It never makes a decision or
  advances a replay.
