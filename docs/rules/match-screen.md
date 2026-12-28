# Match screen and card faces

Code: `src/ui/football_match_*.py`, `football_card_faces.py`. Spec for card faces:
[card-energy-redesign-proposal.md](../card-energy-redesign-proposal.md) §1. Coin toss,
2:00 popup, clock notes: [match-flow.md](match-flow.md). What stays hidden:
[defense.md](defense.md). Presentation only: nothing here changes the engine or the save.

## Card faces (one look everywhere, `football_card_faces.py`)

* **Title band:** red for RUN, blue for PASS; a defense uses the color of the play it beats
  ("INSIDE RUN DEFENSE": the play over DEFENSE, or a word a line on a narrow card). Bonus cards are teal and services gray, in the same frame.
* **Picture** (`football_lead_scene.py`): a darker shade of the band's color with the whole lead on
  it, as big as fits, everyone's feet on one ground line.
* **Symbol** (`play_symbols.py`), at the picture's top left: Inside Run a hammer, Outside Run a
  lightning bolt, Short Pass a target, Deep Pass a rocket. A defense has the symbol of the play it
  beats in a white shield, in the same place. The symbol, the player, and the tag never touch: the
  player gets smaller first (`place_scene`), and a picture too low for a player keeps the symbol alone.
* **A defense's two boxes** (`draw_matchup_boxes`) are its foot: green with a check mark and the play
  it stops, red with an X and the two plays of the other type. No words, no yards, and the play it
  only slows is left out. They come from the engine's `family_stop_result`. A pile's top card has no
  room for them.
* **Position tag:** gold, top right on every card, never over the face.
  It is the only place a hand card names its lead; the shop's wide cards also say "LED BY RB".
* **Whose player:** the user's own at that position (colors, [head or Transfer helmet](screens.md#player-pictures)). Payday cards,
  which stand for no one player, show the two plays' symbols (in shields when they pay for stops).
* **TIRED lead** (match only, [energy.md](energy.md)): the player turns gray and dark and the tag
  orange, while the band and symbol stay bright. A card that can't be played is dim all over.
* A bonus card has one of nine object pictures (`football_card_art.py`) with its one
  line.
* The same face is used everywhere a card appears: hand, active slot, shop, Playbook, card picks,
  pile tops, pile popups, and drag image. Finished pictures are cached and shared.
* **Gold title** (plan step 25): in the offense hand a play's title is gold when its lead's perk
  would affect it as things stand now (`CardPreview.perks_on`): Bulldozer on runs, Clutch on 4th
  down, Broken Record when the play repeats, Moneybags with AP saved. Iron Man never lights it. Dark
  outlines keep the gold readable on red and blue. No perk name or symbol is ever on a card.
* Its letters wave (`motion.TitleWaves`): once when the title turns gold and when the human's turn
  begins, then about every 3 s (`TITLE_WAVE_EVERY_MS`), only on cards that can be played, and
  never during a replay, drag, or popup. Between waves it asks for no frames.
* **Defense cards never turn gold, light up, or wave.**
* Titles are whole, breaking only at spaces and the name's own hyphens, and fitted inside
  the thick selected frame, so selecting a card never changes its font or line breaks.
* **Hand play card:** band, picture, four energy pips (half pips for half bars), then variants at
  the bottom left and the clock at the bottom right.
  No expected yards: they show only in the hover box.
* **Hand defense call:** the same without a clock: its foot is the two boxes, as tall as a play's
  foot so every card's energy lines up, and its variants have a row of their own under the picture.
  Its name is never cut, and every defense's title in a hand is the same size.
* A play's football name ("Toss Run") is only in the hover box and the Collection.
* **Hand movement** ([screens.md](screens.md#movement)): the selected card eases up, and the
  hand to choose from ripples every 6 s, only while the game waits for a card: never during a
  replay, coin toss, drag, or popup. The other hand and the active slot stay still. Every card
  moves alike, playable or not, so the ripple says nothing about them.
* Shop and Playbook plays keep their standard yards and clock.
* The shop's player-upgrade cards name the position in one size for every position:
  the biggest that keeps the longest (CORNERBACKS, LINEBACKERS) whole.
* **Variants** (`football_card_variants.py`) are the special effects and the two card
  upgrades. Each has a round symbol: LAST 2:00, 3RD & 4TH DOWN, RED ZONE, WHEN BEHIND,
  1ST 3 SNAPS, GROWS, REPEATS, STAYS UP, 1ST DOWNS, TIRES, COPIES, NEW PLAY, SAME LEADER, DRAWS, BALL HUNTER,
  SAME DEFENSE, NEW DEFENSE, GOAL LINE, POWER UPGRADE, NO-TIRE UPGRADE.
  Up to three sit in a row at the bottom left (over a defense's boxes), the effect first. No effect words are on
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
  the card and one per variant, with its symbol, its name and any count, and its
  one line. The card's box has its symbol or shield at the top right. They never cover the card or leave the window.
  This holds in the hand, active slot, shop, Playbook, and pile popups. A version whose yards depend on the
  moment also says what it is worth now ("+3 yards now", `yards_now`).
* **Big Play** (plan step 29): a play's box in the hand says "14% big play if open", the real chance after
  the lead's stat, Home Run, and the card's effect; "if open" because the rival's call is secret. Not on a
  try. Your own defense call says "Led by your LB · Big Play 9%". Both have the human's Open Field, Bombs Away,
  Run Blitz, and Pass Rush in; a call whose chance differs says "Big Play 13% on runs, 9% on passes".
* In a match the card's box names each of the lead's perks in gold with its line under it.
* Secret: a rival call's art, variants, and effect are never shown.
* A special card has its plain card's name. Where there is one line and no card to hover
  (strip, Play Log, messages) it reads "OUTSIDE RUN · LAST 2:00" (`card_title`); when the
  strip's detail row can't hold it beside a very long team name, the team name gives way.
  The field's tag ("YOUR INSIDE RUN DEFENSE") starts with its shield, is the call's red or blue, ends with its lead's position in gold,
  and adds your own call's effect in words, gold while it applies.
  The Playbook groups cards by play, the plain card first, then defense calls the same
  way, then bonus cards. The draw pile lists A-Z by name, effect, upgrades, and copy id, so
  its order says nothing about the next draw.
* Card names are always plain text: a stat word inside one never
  gets its stat icon, wherever the name is drawn. `StatIconFont` skips catalog card names;
  stat descriptions keep their icons.
* **After a rival play** the box under the field shows the play's symbol on its red or blue tile beside
  the shield of the human's own defense (`Outcome.matchup`, `draw_versus`), then the name and STOPPED or
  SLOWED. Only on the rival's snaps, never a try: on the human's own plays `matchup` is always empty,
  since it would tell the rival's call. The symbols get smaller before any words do.
* While the human picks a defense, the box's right side says only "PICK A DEFENSE".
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
  with the outcome, the score, and one button that says what happens next: RETURN when the
  rival kicks off or punts to you, KICKOFF when you kick off, TAKE THE BALL after a turnover,
  failed fourth down, missed field goal, or blocked punt, else CONTINUE. The
  button plays the possession change. One click per rival drive; Enter or Space presses
  it.
* SKIP TO END OF DRIVE (S) jumps to the box, never past it. A 2:00 warning inside the
  drive pauses the replay first.
* The box is skipped when a run is resumed.
* When the possession change is on the snap that also ends a period, the box keeps its
  headline, adds the period end to the detail ("INTERCEPTION · HALFTIME", "END OF
  REGULATION"), and its button matches what comes next: KICKOFF or RETURN at halftime (the
  team that received the opening kickoff kicks), CONTINUE into
  overtime (no kickoff) or at the end of the game; never TAKE THE BALL.
* Every rival drive box in overtime says CONTINUE; a round that ends tied adds "END OF
  OT1" to the detail.
* A drive that simply runs out the half also shows KICKOFF or RETURN.
* The box and Play Log add the same period end ("· HALFTIME") to the snap's detail line.

## Replays

* Multi-event updates replay one event at a time, blocking input until done or skipped. A play
  lasts 1 second, or 2 when it shows a perk, either team's, that did more than nudge the yards
  (`EVENT_DURATION_MS`, `PERK_EVENT_DURATION_MS`, `play_ms`). Only the hold at the end is
  longer: the arrow, plate, and banner open at their usual speed. Everything that depends on a play's
  time uses that play's own (`MatchPlayback.step_ms`). The human's own single plays block
  nothing.
  A match's final events always replay before the result screen.
* Nothing says how long a rival drive will be until it ends. The label is "REPLAYING · PLAY 6 ·
  [S] SKIP", never with a total, or "REPLAYING · [S] SKIP" while nothing numbered shows
  (`replay_label`). The drive chart waits for the end of the drive, also behind a 2:00
  warning; the Play Log and the Depth Chart's energy stop at the play on screen.
* Plays are numbered from the start of the rival's drive, through a 2:00 warning: its snaps,
  punts, and field goals. Kickoffs, tries, defense calls, and the human's plays get no number.
* Hands, piles, and opponent counts are dimmed meanwhile, since they already show the
  post-replay decks.
* A kickoff that runs out a half is recorded with the next half's possession. `kicking_side`
  names the kicker from the play before it instead: the team that scored the field goal or
  tried the conversion, or gave up the safety. The arrow, plate, box, Play Log, drive chart,
  and scoreboard all use it.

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
  inside the hand area: they never cover the box under the field or the card. The card's own box
  shows its name and what it does, the lead's perks, your head coach for that side ("RUN HEAVY
  COACH", its line), then the live estimate lines (the blind estimate),
  ending "Rival call: secret" on plays.
* When the card's box would be taller than the hand's rows (`TALL_BOX`), the coach gets a box of its own
  beside it. An ASSISTANT COACHES box lists the human's own coaches that depend on the moment, each with its
  line; never a rival's. Titles turn gold for the lead's perk, never a coach.

## Trigger tags

* Every line's trigger is a small tag (`effect_tags.py`), the effect in plain text after it. In a match it is
  gold when the effect counts on this play and gray when it doesn't; for a card in hand, if it were
  played now. Everywhere else (shop, draft, Playbook, Collection, pile popups) it is always gold.
* The answer is the engine's (`football_effect_live.py`, which asks the same functions that resolve a play);
  the screen never works a rule out itself.
* An offense tag is gray while the human can't call a play. RIVAL RUN, RIVAL PASS, and RIVAL REPEAT are gray
  until the rival's play is known, and nothing about a rival's secret effects lights or hints.
* FIRST DOWN draws stay gold on any play that can earn one; Pickpocket's is gold only on 3rd down; Bounty
  Hunter's until its limit is reached.

## The result on the field (`football_match_plate.py`)

* When a play's arrow is drawn (400 ms), a dark plate flips open over its tip (250 ms) and
  stays until the next play starts. Both teams' plays; the words come from `Outcome.plate`.
* The play's offensive lead comes first, face then position: "RB +16", "WR INCOMPLETE". Both teams'
  plays, a rival's lead in the rival's colors. Never on kicks, the TOUCHDOWN! banner, or a ball
  the other team ran back to score. Where it would cover something the face goes first, then the
  position, never the result (`fit_plate`). It says nothing about the defense call or its lead.
* Yards use `format_yards`, so the plate and the Play Log always agree: "+19", "-3", "NO
  GAIN". Everything else is named: INCOMPLETE, INTERCEPTION!, FUMBLE!, TURNOVER ON DOWNS,
  SAFETY, PUNT 42, FIELD GOAL GOOD / MISSED, BLOCKED!, EXTRA POINT GOOD / MISSED, 2-PT GOOD /
  FAILED, RETURNED FOR 2, RETURNED 26, TOUCHBACK.
* Colors: run red, pass blue (like the arrow), scores gold, turnovers orange, kicks white.
* A sack is only a loss ("-6"): events don't mark one, and calling the human's a sack would
  say the rival's secret call stopped it. "SACK -6" shows only for the human's own Stunt Sack.
* Every touchdown, returns included, opens the TOUCHDOWN! banner across the playing field
  instead. Its letters flip in one after another and all land within 400 ms of the arrow;
  1.5 s after the arrow it closes to a TOUCHDOWN plate. It never holds input, the next play or
  card clears it, and in a replay the next event does: there it stays wide open until its
  play ends. The end zone still flashes.
* A play that shows a perk that did more than nudge the yards gets a second line on its plate: the perk's name in gold, then what
  it did in white ("CLUTCH · +6 YDS", the badge's text), always whole. It opens with the
  plate. For a touchdown it hangs on a small tag under the banner, opening and closing with
  it, then goes on the TOUCHDOWN plate. The plate grows upward for it.
* **A big play** (plan step 29) by the human's offense says BIG PLAY on that second line, beside a perk if
  one shows ("HOME RUN · BIG PLAY"). When the human's own defender's Big Play wrecked a play, the
  line is "BRICK WALL LB · WRECKED IT". Neither adds time to a replay. A rival's big play keeps its note in
  the box; a rival defender's Big Play never shows ([defense.md](defense.md)).
* One perk only, `main_perk`: the one closest to the result (see the box, below).
* The perks that work on many plays (`_QUIET_PERKS`: the yard perks except Clutch and Last Stand,
  Clock Killer, Bruiser) are quiet:
  a badge is all they get: no plate line and no extra second.
* A play that a Challenge reverses loses its plate or banner, perk line included, with its arrow.
* The plate stays between the end zones and off the ball, arrow, down marker, down tag, YOUR
  DEFENSE, PAUSE, and SKIP. The down tag moves up where the replay's buttons would cover it,
  and YOUR DEFENSE moves left of the down marker where it would cover that.
* On the drive chart only the play being animated has a plate: old rows have none, and none
  shows under the result box. It takes a spot that covers no old row, or on a full chart the
  one that covers least.

## The box under the field (`football_match_outcome.py`, `football_match_badges.py`)

* It leads with the play's name in its run or pass color. Under it: what the field doesn't
  say (FIRST DOWN, touchdown yards, HALFTIME, WHY reasons), then the team.
* Every perk in `shown_perks` gets a framed badge: the player's picture in the team's colors
  (the human's real look; a rival's position art), the perk's name, and what it did. The
  quiet ones come last. A rival's defense perks are never among them ([defense.md](defense.md)).
* Two badges stand side by side when both fit whole; otherwise they take turns with
  a "1/2" count: in a replay the play's time is split evenly, so each is seen once;
  on the human's own plays, and while a replay is paused, a turn is 1.5 s.
* Nothing is ever cut with "...". With little room the detail gives way first, a whole part at
  a time (the team, why the clock stopped, the WHY reason, the period end, the notes); the play's name, badges, prompt, and buttons stay whole.
* On the human's own play a badge slides in after the arrow (650 ms) and stays until the next
  play. In a replay it comes 100 ms in, with a short slide.
* A badge shows only during its own play and leaves when the next one starts; the drive result
  box hides it. Nothing stays longer: a badge over a later play looks like that perk helped it.
* Hovering or clicking a badge shows the perk's rules under the box: rules only, no READY or
  USED status.
* Decision buttons (fourth down, Challenge) stand at the right. Their keys and clicks are
  unchanged.

## Pausing a replay

* PAUSE [P] stands left of SKIP during any replay; the button and the P key freeze the play on
  screen. It becomes a green PLAY [P], and the box says "PAUSED · PRESS P TO PLAY". PLAY goes
  on from the exact moment it stopped. SKIP ends the pause too.
* An open perk's rules (a badge's, or the tray's popup) also hold the replay ("PAUSED WHILE
  YOU READ"); closing them lets it go on, unless the human had paused it.
* While paused, badges still take turns and the tray and badges can be hovered and clicked. A
  badge being read stays put.
* The scoreboard's PAUSE [ESC] opens the pause menu, and the replay stands still behind it.
* What holds a replay is a set of reasons in `FootballMatchScreen._holds`. It is dropped when
  the replay ends, on another match, and on leaving, and is never saved.

## Field, scoreboard, and popups (`football_match_field.py`, `football_match_drive.py`)

* Both end zones have diagonal pixel stripes in the team's color and its name in big
  pixel letters running along the zone: the biggest size whose lines (broken at spaces)
  fit, so the longest names stay whole; a rival falls back to its abbreviation only when
  even the narrow font can't hold its name. The ball never bobs.
* The rival drive box shows each team's whole name over its score in big pixel digits.
* The coin toss coin is a pixel sprite: it spins in a few stepped widths (full face to
  edge) and bobs by whole dots, never smooth-scaled, and asks for frames only while
  spinning. The coin toss and 2:00 WARNING use the popups' kit panel, like the pause menu, kick confirm, and Play Log.

## The rival's coaches

* Two chips under the rival's name on the scoreboard, offense then defense (`football_rival_coaches.py`):
  the coach's name, or SECRET for Same Defense and New Defense. Hover, Tab, or a click shows what it does to
  you in the same line from your side ("YOUR PASS: -2 yards").
* Hand Raid's and Wear Down's boxes also show beside any of your play cards you hover.
* The rival's face-down hand counts and the football sit under the chips.

## Perk tray

* One chip per player, with the position: offense on the top row and defense below.
* The tooltip and popup name each perk (both, for a Dual-Threat player) with its line and tag. A
  Bounty Hunter also says the AP earned this game ("+3 AP SO FAR"), as in the Depth Chart.
* Hover or focus shows a tooltip; click or Enter toggles a rules popup that takes keys and
  clicks until Esc, Enter, or a click outside closes it. It never makes a decision or
  advances a replay.
