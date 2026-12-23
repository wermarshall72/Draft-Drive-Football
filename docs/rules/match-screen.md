# Match screen and card faces

Code: `src/ui/football_match_*.py`, `football_card_faces.py`. Spec for card faces:
[card-energy-redesign-proposal.md](../card-energy-redesign-proposal.md) §1. Coin toss,
2:00 popup, clock notes: [match-flow.md](match-flow.md). What stays hidden:
[defense.md](defense.md). Presentation only: nothing here changes the engine or the save.

## Card faces (one look everywhere, `football_card_faces.py`)

* A band on top: RUN red, PASS blue, DEFENSE CALL in the color of the family it stops,
  with a sword (offense) or shield (defense) where it fits; BONUS gold, SERVICE,
  FALLBACK. The full label in the big pixel font when it fits, else in the narrow font
  (DEFENSE CALL), and the short label (DEFENSE) only when even that can't fit. The
  label is chosen for the width inside the selected frame, so selecting never changes it.
* The name at the biggest size that fits: the big pixel font on up to 2 lines, else the
  narrow font on up to 3, breaking only at spaces and the name's own hyphens
  (QUARTERBACK alone may break as QUARTER-BACK). It is fitted inside the thick selected
  frame on every card, so selecting a card never changes its name's font or line breaks.
* The family line (pile popups too) only when the name doesn't say it, on two lines if
  needed; it gives way to a bigger name.
* One row per position: its code in the big pixel font with its energy pips on the same
  row in a match ("QB ■■■■", four pips, half pips for half bars) and a gold star at the
  row's corner when its perk is ready (the perk text is in the tooltip).
* Yards / clock cells with no "~": the live hand says EST YDS and CLOCK at every width;
  the unused hand's printed numbers say BASE (one BASE under both cells when BASE YDS and
  BASE CLOCK can't fit), so they never pass for live estimates.
* A defense call shows STOPS over the whole family, never shortened, in one narrow size
  (`STOPS_SIZE`) on every defense face (hand, shop, Playbook, deck pile popup): the
  size that keeps PLAY-ACTION PASS whole on the narrowest hand card. The family wraps
  under STOPS when needed, breaking inside a word only after its own hyphen ("PLAY-" /
  "ACTION" / "PASS"); a hand's STOPS boxes are all as tall as its longest family needs.
* The shop's player-upgrade cards name the position in one size for every position:
  the biggest that keeps the longest (CORNERBACKS, LINEBACKERS) whole.
* Small faces (piles, Read Keys) break names the same way as big ones.
* A copy's card upgrades (plan step 22G) show as marks in a row just under the band:
  a gold "+3" (Power Upgrade) and three full green pips (No-Tire), on hand cards, the
  active slot, Playbook cards, the discard pile top, and the pile popup's tiles; every
  name and caption stays whole on the narrowest card. Only the human's own copies are
  drawn, so a rival call's upgrades never show.
* A special card's tag (`football_card_tags.py`: 3RD & 4TH DOWN, LAST 2:00, RED ZONE,
  WHEN BEHIND, 1ST 3 SNAPS; 22E: GROWS, REPEATS, STAYS UP, 1ST DOWNS, TIRES) sits at
  the bottom of the name area in `CARD_TAG_SIZE`, on hand, shop, and Playbook faces, and
  on small faces (discard top, pile popup, Read Keys) without counts. In
  a match it is gold (`CARD_TAG_ON`) when the effect applies on the current snap ("WHEN
  BEHIND +7" while trailing by 7) and dim (`CARD_TAG_OFF`) otherwise; a play's tag
  reads the human's own snap or try, a call's the rival's. Counts show once above 0:
  "GROWS +2" (shown whoever has the ball, since your own runs are public; gold on your
  snaps, dim on a try), "STAYS UP +3", "1ST DOWNS +1". REPEATS is gold once the rival
  has a previous snap this drive. TIRES is gold only on the call in force (the active
  slot and the field tag) during the rival's snaps, never a hand copy or a try.
  Outside a match it is white. The tooltip and inspect panel add the
  effect's one-sentence rule. The field's YOUR DEFENSE tag shows your own call's tag
  under it, in the same colors. A rival call's tag or effect is never shown.
* A special card has its plain card's name, so the tag tells them apart everywhere. Where
  there is one line (tooltip and inspect titles, strip, Play Log, messages) it reads
  "TOSS RUN · LAST 2:00" (`card_title`); when the strip's detail row can't hold it beside
  a very long team name, the team name gives way. The Playbook groups plays by family, the
  plain card first, then defense calls the same way, then bonus cards. The draw pile lists
  A-Z by name, tag, upgrades, and copy id, so its order says nothing about the next draw.
  Read Keys shows the rival's tags but not its upgrades.
* Card names are always plain text: a stat word inside one never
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

* The drive chart covers every event since the drive began (so an older save's Green
  Dog splits are included) and stays until the human's next play.
* Between a score and its automatic kickoff the screen shows a kickoff-pending view, not
  the placeholder drive the simulator records.
* Play lines: run red, pass blue, other grey. The field shows only the human's own
  active defense call, and the scoreboard the rival's face-down hand counts, never
  identities.

## Hands

* Only the group for the current decision is selectable. Two-point tries use offensive
  play cards.
* Hands shrink, then scroll, to fit. Scrolling reveals a playable card once per decision.
* The hover tooltip sits beside the card (left of it when there is no room on the right),
  inside the hand area: it never covers the outcome strip or the card. It shows the
  card's name and what it does, then the estimate lines, ending "Rival call: secret" on
  plays; when space runs short, estimate lines go first, never the name, the text, or
  the secret line.

## Outcome strip (`football_match_outcome.py`)

* The headline on top, the detail (and any WHY reason) under it, the prompt or replay
  label at the right. Nothing is shortened to make room for something else: the strip
  picks the first layout where the headline, detail, callout pill, and prompt are all
  whole. The prompt is a right-hand column (big font, then narrow); a one-line prompt
  or replay label may move up beside the headline so the detail runs under it. The
  callout pill sits at the right of the detail row, else beside the headline. The
  detail uses the big pixel font when it fits, else the narrow one; the headline drops
  to the narrow font only when nothing else fits.
* Decision buttons (fourth down, Challenge) stand full height
  at the right, with labels in the big font, then the narrow one; when even that
  leaves too little room, they shrink to the headline row's height and stand at its
  right, so the detail runs on under them. Their keys and clicks are unchanged.

## Field, scoreboard, and popups (`football_match_field.py`, `football_match_drive.py`)

* Both end zones have diagonal pixel stripes in the team's color and its name in big
  pixel letters running along the zone: the biggest size whose lines (broken at spaces)
  fit, so the longest names stay whole; a rival falls back to its abbreviation only when
  even the narrow font can't hold its name. The ball never bobs.
* The rival drive box shows each team's whole name over its score in big pixel digits.
* The coin toss coin is a pixel sprite: it spins in a few stepped widths (full face to
  edge) and bobs by whole dots, never smooth-scaled, and asks for frames only while
  spinning. The coin toss and 2:00 WARNING use the popups' kit panel with the title in
  its strip, like the pause menu, kick confirm, and Play Log.

## Perk tray

* A chip for every perk the human's roster carries, offense on the top row and defense
  below; limited perks have a status dot.
* Momentum's and Hot Hand's chips show the current bonus ("RB +3", "QB +4"); their
  status, the tooltip, and the Depth Chart and player popup tag read "NOW +3" during a
  game. A Late Bloomer's Depth Chart tag reads "GREW +N" in and out of a game.
* Hover or focus shows a tooltip; click or Enter toggles a rules popup that takes keys and
  clicks until Esc, Enter, or a click outside closes it. It never makes a decision or
  advances a replay.
