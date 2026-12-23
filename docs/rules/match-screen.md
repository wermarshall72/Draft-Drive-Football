# Match screen and card faces

Code: `src/ui/football_match_*.py`, `football_card_faces.py`. Spec for card faces:
[card-energy-redesign-proposal.md](../card-energy-redesign-proposal.md) §1. Coin toss,
2:00 popup, clock notes: [match-flow.md](match-flow.md). What stays hidden:
[defense.md](defense.md). Presentation only: nothing here changes the engine or the save.

## Card faces (one look everywhere, `football_card_faces.py`)

* **Art** (`football_card_art.py`): the title on top of a solid color area with the picture
  under it. RUN red, PASS blue; a defense call uses the color of the play it stops. Each of
  the 12 plays and calls has its own X's and O's diagram: X's black, O's and arrows dark
  gray, faded marks the other team's players or a fake. A bonus card has one of nine object
  pictures on teal, with its short text (`bonus_short_text`).
* Diagrams are sharp pixels drawn from coordinates and cached. Narrow cards (down to 72 px)
  use fewer marks, and short art folds or crops the diagram; X's never touch each other and
  the title never overlaps the diagram. The same art is used everywhere a card appears:
  hand, active slot, shop, Playbook, pile tops, pile popups, drag image, and Read Keys.
  Very small faces may drop the extra marks, never the title or the color.
* Titles are whole, breaking only at spaces and the name's own hyphens, and fitted inside
  the thick selected frame, so selecting a card never changes its font or line breaks.
* **Hand play card:** art, the two positions with their energy ("QB ■■■■", four pips, half
  pips for half bars), then variants at the bottom left and the clock at the bottom right.
  No expected yards: they show only in the hover box. A gold star sits at a row's corner
  when its perk is ready.
* **Hand defense call:** art, the two positions on one row, STOPS and the play type on two
  lines, then variants. A narrow card may use two energy rows and a shorter picture. STOPS
  wording is never cut; "PLAY-ACTION" stands for Play-Action Pass where that can't fit
  (`STOPS_SHORT`).
* **Hand movement** ([screens.md](screens.md#movement)): the selected card eases up, and the
  hand to choose from ripples every 6 s, only while the game waits for a card: never during a
  replay, coin toss, drag, or popup. The other hand and the active slot stay still. Every card
  moves alike, playable or not, so the ripple says nothing about them.
* Shop and Playbook cards keep their standard yards and clock, or the STOPS line.
* The shop's player-upgrade cards name the position in one size for every position:
  the biggest that keeps the longest (CORNERBACKS, LINEBACKERS) whole.
* **Variants** (`football_card_variants.py`) are the special effects and the two card
  upgrades. Each has a round symbol: LAST 2:00, 3RD & 4TH DOWN, RED ZONE, WHEN BEHIND,
  1ST 3 SNAPS, GROWS, REPEATS, STAYS UP, 1ST DOWNS, TIRES, POWER UPGRADE, NO-TIRE UPGRADE.
  Up to three sit in a row at the bottom left, the effect first. No effect words are on
  the card. The small symbols are drawn for their size, not shrunk from the big ones.
* In a match variants are muted at rest and in full color while the card is hovered or
  selected. A gold ring shows, at rest too, while an effect applies on the current snap.
  A play's effect reads the human's own snap or try, a call's the rival's. Upgrades have
  no ring. Outside a match (shop, Playbook) there is no ring and always full color.
* Counts show on the symbol once above 0: "+2" on Grows (whoever has the ball, since your
  own runs are public), Stays Up, and 1st Downs. Repeats has its ring once the rival has a
  previous snap this drive. Tires has it only on the call in force (the active slot)
  during the rival's snaps, never on a hand copy or a try.
* **Hover boxes** (`football_card_boxes.py`): hovering or focusing a card opens one box for
  the card and one per variant, with its symbol, its name and any count, and one plain
  sentence (`EFFECT_TEXT`, `UPGRADE_TEXT`). They never cover the card or leave the window.
  This holds in the hand, active slot, shop, Playbook, and pile popups.
* Secret: a rival call's art, variants, and effect are never shown. Read Keys shows the
  rival's effect variants but never its upgrades.
* A special card has its plain card's name. Where there is one line and no card to hover
  (strip, Play Log, messages) it reads "TOSS RUN · LAST 2:00" (`card_title`); when the
  strip's detail row can't hold it beside a very long team name, the team name gives way.
  The field's YOUR DEFENSE tag adds your own call's effect in words, gold while it applies.
  The Playbook groups plays by family, the plain card first, then defense calls the same
  way, then bonus cards. The draw pile lists A-Z by name, effect, upgrades, and copy id, so
  its order says nothing about the next draw.
* Card names are always plain text: a stat word inside one never
  gets its stat icon, wherever the name is drawn. `StatIconFont` skips catalog card names;
  stat descriptions keep their icons.
* Rarity outlines stay on every card. A selected card has a yellow frame; a narrow one
  keeps its rarity as the line just inside it.

## Yards are whole numbers in a match (display only)

* The hand's hover box ("~6 yds expected", keeping the "~") and the strip / Play Log.
* `format_yards`: half up; losses half away from zero; a gain short of the line to gain
  rounds toward zero; one that reaches it shows at least the distance rounded up; 0 is "NO
  GAIN".
* Shop and Playbook cards and their hover boxes keep one decimal.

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
* The hover boxes sit beside the card (left of it when there is no room on the right),
  inside the hand area: they never cover the outcome strip or the card. The card's own box
  shows its name and what it does, then the live estimate lines (the blind estimate),
  ending "Rival call: secret" on plays.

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
  spinning. The coin toss and 2:00 WARNING use the popups' kit panel, like the pause menu, kick confirm, and Play Log.

## Perk tray

* A chip for every perk the human's roster carries, offense on the top row and defense
  below; limited perks have a status dot.
* Momentum's and Hot Hand's chips show the current bonus ("RB +3", "QB +4"); their
  status, the tooltip, and the Depth Chart and player popup tag read "NOW +3" during a
  game. A Late Bloomer's Depth Chart tag reads "GREW +N" in and out of a game.
* Hover or focus shows a tooltip; click or Enter toggles a rules popup that takes keys and
  clicks until Esc, Enter, or a click outside closes it. It never makes a decision or
  advances a replay.
