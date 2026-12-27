# Desktop screens, styles, and redrawing

Code: `src/ui/`. The desktop app is the main experience; Steam and a possible Apple app
are long-term goals.

## Styles

Desktop UI styles live only in `src/ui/style.py`: typefaces, `TEXT_n` font sizes,
`RADIUS_n`, `STROKE_n`, named spacing, every color. Screens import names, never raw
values. Geometry inside a layout stays local.

The look (plan step 22J, [mockups](../mockups/balatro/)) is flat pixel art, 1 mockup pixel
= 2 game pixels:

* **Two pixel fonts**, drawn unsmoothed. A `TEXT_n` value is a line height that picks the
  font: multiples of 9 are the 5x7 mockup font (`pixel_font.py`, with its hard shadow
  counted in the size), multiples of 17 the narrow font (Jersey 10, for long text). Never
  pass a raw size. Text that doesn't fit uses the narrow font (`fitted`) before it is
  shortened.
* **Boxes** are dark gray with corners rounded in whole 2-pixel steps (`pixel.rect`, which
  caches each shape): no bevel, inner shading, or gloss.
* **Background:** every screen but the match and the main menu draws `pixel.turf_field`, a still, muted green
  turf with faint yard lines. The match is plain dark gray, so the football field is the
  only green; the main menu has its own stadium scene (below). No stars, scanlines, or glow. Text right on the turf must stay easy to read.
* **Buttons** are flat and rounded with only a small drop shadow (`pixel.button_face`).
  Their color says their job (`style.BUTTON_ROLES`; `widgets.VARIANT_ROLES` gives each
  button variant its role):

  | Role | Color | Job |
  |---|---|---|
  | `go` | green | Moves you forward: Start Match, Draft, Hire, Continue, Got It, Yes |
  | `spend` | orange | Spends AP: every price button, slot unlocks, Next Day |
  | `open` | blue | Opens or changes a view: Playbook, Depth Chart, Kick, Settings, filters |
  | `back` | gray | Pause, Back, Close, Cancel, No, Return to Menu from the pause menu |
  | `danger` | red | Only quits, abandons, or deletes |

  A disabled button is clearly dimmer (`BUTTON_OFF`), whatever its role.
* **Yellow** means title, selection, or keyboard focus. The focus ring has a dark gap, so
  it shows on every button color.
* **Team colors** (`team_colors.py`) stay on end zones, uniforms, helmets, coach clothing,
  scoreboard team boxes, card backs, the main menu's stadium scene, and the champion screen. Result
  stat bars and the small team marks on results and the bracket keep them too, since they
  say which team is which. Never on frames, title bars, popups, menus, match deck boxes,
  card backgrounds, or buttons (the players on cards do wear them).
* **The user's own players** wear the profile's two colors everywhere (draft, shop, roster
  strip, Depth Chart, player popup, play and defense cards, the yards plate), picked when drawn (`player_art.jersey_colors`), so
  saves store no colors. `team_colors.uniform_colors` keeps two dark or alike colors
  readable. Skin tones and Transfer gear are the player's own.
* Normal text needs 4.5:1 contrast. `DIM` is only for disabled items and decoration.
* Sword = offense, shield = defense; stats keep the power, Big Play (a blue
  lightning bolt), and stamina icons.
* Player power shows at most one decimal on every screen (halves round up, whole numbers
  stay whole: "53.6", "66"), always through `format_power` in `stat_text.py`; power
  changes use `format_power_change` ("+0.5").
* **AP** always has the gold whistle icon (`pixel` icon `whistle`, style's yellow) just
  before its amount: the shop wallet, every price button, NEXT DAY, slot unlock prices,
  coaches, the "+N NEXT SHOP" line, and inspect panels. Never a coin, with two approved
  exceptions (plan step 22K, `draw_gold_disc`): the gold "AP" disc on Payday cards and the
  gold "+1" Sponsor badge. Sentences
  ("NEED 2 MORE AP", the saving hint, the removal banner) have no whistle.
* **Run tracker** (`run_tracker.py`): coach pick, draft, shop, results, and bracket, never
  the match. Draft, 10 weeks, 3 playoff rounds; only the current stop is labeled; wins
  green, losses red, a skipped Bye Week neutral (also the current week while a bought
  Bye Week waits for the main button), future dim. Read from run state only.

## Player pictures

Code: `player_art.py` (everything drawn), `perk_heads.py` (skin tones); names in `football_appearance.py`
(`POSITION_ART`, saved with the run). Pictures: `src/ui/assets/players/`, all made by a script.

* **The look** (approved 2026-12-25): smooth outlines and rounded shading, no blocky pixels. A standing
  player's head is centered on a short neck that curves under the skull. Both linemen show no neck: the
  head sits low between the shoulders, a little forward, with a flat back. `docs/art-sources/arcade-look/`
  is the frozen reference: never change it, and nothing may import from it.
* Each of the eight positions has its own picture. Offense faces right and defense faces left,
  on both teams and every screen. The files already face the right way; no screen mirrors anything.
* A highlighted draft candidate switches to the stiff-arm pose for every position
  (`highlighted_pose`), facing the same way as the position's own picture.
* **Heads** (plan step 30): a drafted player wears no helmet. Each of the 20 perks has one head,
  the same on every body, and his neck and arms are his face's skin tone (`HEAD_SKIN`). What a player
  wears (`worn_by`) is read from his perk each time he is drawn and never saved. The headband of Clutch
  and the beanie of Pickpocket are the team's color.
* **Helmets** are only for Transfers, in the team's color, with no visor or gold rim: Rare has a
  silver stripe over the top, Very Rare a gold stripe and a gold star on the side, each with a dark
  edge. Under it are the usual face and the saved skin tone. A plain helmet (no stripe) is worn by
  every rival defender ([defense.md](defense.md)) and a player drawn with no roster.
* Hands, arms, and the ball stay in front of a head; beards, long hair, and chains go over the jersey.
* Every head at a position gets the same size of body: pictures are laid out around
  `player_shape`, everything any head or helmet there may cover, so tall hair is never cut off.
* Close-ups always use the same plain shoulders, so no hand or ball gets in.
* **Colors:** no team color is painted into a picture. Beside it, a `_tint` picture says how much of the
  main color, second color, and skin tone goes where (red, green, blue; 127.5 is the color itself, 255
  twice as bright), and `_paint` adds them.
* **Making them:** `scripts/process_perk_heads.py` draws every picture (about 15 seconds) from the heads in
  `docs/art-sources/perk-heads/` and the uniforms in `src/ui/assets/draft_players/`; never edit those
  originals. Its parts are the `scripts/arcade_*.py` files. It prints where each face is: copy a changed one
  to `_FACES`, which places close-ups and tags.
* They are drawn at about 1.5 times the largest size any screen shows (the player popup and the Collection),
  so they are always shrunk, never enlarged. Fullscreen enlarges the finished 1280x720 screen.
* `scripts/process_player_art.py` rebuilds the original D-line, linebacker, and cornerback uniforms from
  `docs/mockups/balatro/step24b/`.
* A tag on a picture goes behind the player, never over the face or a helmet's stripe or star
  (`transfer_badge_rect`; a Transfer stands `TAG_ROOM` pixels away from his).
* Player art is shrunk smoothly only with `shrink` and drawn with `blit_shrunk` (`surfaces.py`), as
  are the heads from `player_head` and `look_head`. A plain `smoothscale` and `blit` mix the black
  stored in see-through pixels into the edges. The only outline is the one drawn in the art: no
  halo or shadow is added around a player.

## Coach pick and player draft

Code: `football_coach_view.py`, `football_player_draft_view.py`. Both follow their mockups
([README](../mockups/retro/README.md)) at the mockup grid doubled, without the mockups'
sample text, RISK/STAM, or pair style tags.

* **Selected card (draft):** the selected candidate is raised 6 game pixels with a yellow
  frame and the still arrow above it; its green button has the play
  arrow (DRAFT <POSITION>). Its pointer area covers both heights, so it never
  flickers. The cards ripple and lift ([Movement](#movement)).
* **One candidate is always selected:** the first when the screen opens and after each draft
  pick, then the hovered one (it stays selected when the pointer leaves the cards), else
  the keyboard's. The card shown selected is where keys start: Right, Down, and Tab go to
  the next card; Left, Up, and Shift+Tab to the one before. Arrows wrap round the cards
  (Left from the first goes to the last); Tab goes on to PAUSE after the last card, which
  shows no card selected, and on to the first again. Enter drafts the selected
  card.
* **Coach pick (plan step 26):** CHOOSE YOUR STAFF, after
  [a-pick-each.png](../mockups/balatro/step26/a-pick-each.png): the three offense coaches offered, then the
  three defense coaches, one card each with the portrait in the team's color, the name, and its line. One of each
  is picked on its own; picking another on that side switches. A picked card has the yellow frame,
  yellow name, and PICKED; the highlighted one is raised with a white frame. YOUR STAFF says who is
  picked ("RUN HEAVY + ?"), and HIRE STAFF is off until one of each is.
  * Nothing is picked or highlighted at first. The first key only shows the highlight. Left/Right go
    round the cards, Enter or Space picks, Down goes to HIRE STAFF once it is on, Up to PAUSE, Tab
    visits everything. The pause menu and Collection keep the picks.
  * Three random coaches a side (plan step 28, [shop.md](shop.md#head-coaches)). Names are one size, whoever is offered.
* **Draft roster rows:** an open pick shows its position and UP NEXT or PICKING NOW. A drafted
  pick shows a short position tag and the player's whole name, then PWR.
* **Candidate cards:** the name in the title strip, the portrait, a
  gold-framed box with the perk's line, and the stat box under it: the perk is read first, the
  stats second. The title is the perk and position ("BROKEN RECORD QB"). The stat box has three evenly spaced rows,
  each an icon and its full word: POWER with its number,
  then BIG PLAY and STAMINA with a bar as long as the box allows and the whole %
  (Big Play's bar is full at 20%). Labels, numbers, and bars keep clear gaps. A strong stat has
  a green up arrow and a green value, a weak one a red down arrow and a red value (`draw_lean`,
  from `stat_leans`); a middling one has neither. The arrows show only in the draft.
* Coach and player names, perk lines, and the team name are never cut with "..."
  (`tests/test_whole_text.py` checks every head coach, and every perk at every position). No player-facing
  text says "partner" or "partnership" (also checked there).

## Shop, Depth Chart, and Playbook

Code: `football_shop_view.py`, `football_shop_card_paint.py`, `football_depth_chart.py`,
`football_review_view.py`, `football_shop_header.py`, `football_shop_roster.py`,
`coach_upgrade_art.py`. The shop follows [shop-22k.png](../mockups/balatro/shop-22k.png);
screenshots in [step22k/](../mockups/balatro/step22k/). Cards use the shared faces
([match-screen.md](match-screen.md)).

* **Header:** SHOP in scoreboard bulbs, a ball flying across now and then
  ([Movement](#movement)), over "WEEK N · DAY N"; the last result, the
  week, and the big run tracker; NEXT OPPONENT with a helmet and the names of its two
  head coaches in yellow (SECRET for Same Defense and New Defense; hover or focus the box for what they do);
  the AP box; PAUSE. While a Bye
  Week is pending the opponent box has no helmet: "WEEK 07 · BYE WEEK" over "NEXT SHOP: WEEK
  08" ("NEXT: PLAYOFFS" in week 10).
* **AP box** (`draw_ap_box`): the AP on hand and, with Sponsors, "+N NEXT SHOP". Icon and
  text stay inside its frame at 0 to +8 and 3-digit totals.
* **Columns:** TEAM, PLAYBOOK, then YOUR PLAYERS (8 tiles) over YOUR COACHES (5 spots, "3 /
  5", empty ones OPEN SPOT). A coach row has the picture, name, short line, and SELL.
* **Selling:** SELL shows the AP it pays; the first press turns it to SURE?, the second
  sells. A click elsewhere, moving focus, or Esc cancels, and that Esc doesn't pause.
* **Coach pictures** (`upgrade_picture`, cached, colors in `style.py`) are smooth, not pixel
  art, and show everywhere a coach does.
* **Bottom bar:** NEXT DAY (orange) with its whistle price, PLAYBOOK and DEPTH CHART (blue),
  the note spot, and the green START MATCH with the play arrow. NEXT DAY shows only its
  current price and is disabled when that is more than the AP on hand; its label (keyboard
  focus, tests) is "NEXT DAY · 2 AP". A price that just rose flashes in a gold box for
  `POWER_FLASH_MS` (`PriceFlashTracker`, `flash_strength`); the drop back to 1 doesn't.
* **Note spot**, first that applies: a transition or error message; the first-visit shop
  tip; else "Next Day costs 1 AP more each time." over "12 new AP + 5 saved." when a shop
  opens with saved AP (`SAVED_NOTE_MS`, 5 s, or until the AP changes; not when a saved run is
  continued), then "5 AP saved for the next shop." The week 13 shop says AP can't be saved.
* While a Bye Week is pending the main button reads "SKIP TO WEEK 8" ("SKIP TO PLAYOFFS" in
  week 10).
* **Focus order:** TEAM's slots, PLAYBOOK's, the players, the coaches' SELL buttons, NEXT
  DAY, PLAYBOOK, DEPTH CHART, START MATCH, PAUSE.
* **Cards:** the hovered or keyboard-focused shop or Playbook card is raised 6 game pixels
  with a yellow frame (a shop card has no arrow above it); its pointer area covers both
  heights. Other cards keep their rarity frame. A price button is orange when you can buy,
  dim when you can't; the card keeps its art and text and its hover details. Locked slots
  have a lock and a gray unlock price, slot 6 UNLOCK SLOT 5 FIRST until then.
* **The assistant coach slot** (plan step 29): a teal frame (`COACH_SLOT`) outside the card's own rarity
  border, with a teal ASSISTANT COACH tab on top. Both rise with the card and stay after it is bought. The
  TEAM and PLAYBOOK titles stand beside their notes at the right, so the tab has the left to itself; it
  touches nothing, raised or not ([shop-coach-slot-dark.png](../mockups/balatro/step29b/shop-coach-slot-dark.png)).
* **Hover boxes** give a coach's one line and, where it changes, its value now.
* The Depth Chart's TEAM COACHES popup lists the special-teams and whole-team coaches.
* **Depth Chart roster cards** are draft cards: name strip, portrait (the flip arrow sits
  on it; a card's back keeps it top right), the POWER / BIG PLAY / STAMINA box with
  bars, and each perk with its line. All eight share one name size; the perk
  text is never cut, the portrait gives up the room instead.
* Every shop offer, Transfer, Depth Chart card, and shop popup is drawn whole at the
  longest real names (`tests/test_whole_text.py`).

## Movement

Code: `motion.py`, `football_shop_sign.py`, `football_shop_opening.py`; times and sizes in
`style.py`. Screenshots in [step22l/](../mockups/balatro/step22l/). A fixed pattern of the
time, never a random number, with no off switch. It shows nothing about the rival's defense
call or which card is best. The turf stays still.

* **Only pictures move.** Click areas, price buttons, hover boxes, and focus stay put.
* **SHOP sign:** a spiraling football crosses it in a shallow arc in 1.1 s when the shop
  appears (after the opening), then every 8 s. Lit bulbs flash white as it passes and fade
  back; unlit ones near it glow faintly. It comes in from the window's edge and leaves behind
  the season box, and never covers the week and day line.
* **Ripple:** 3 s after the cards appear, then every 6 s, a wave runs across them from left to
  right; each rises 6 game pixels (shop) or 4 (head coaches, draft candidates, the match hand)
  and settles in 0.42 s. Every card in the row joins, locked slots included, except the
  selected one. Players, coaches, buttons, Depth Chart cards, and Playbook cards don't ripple.
* **Lift:** the selected card eases up and down over 0.1 s.
* **Shop opening** (2 s, once, on arriving at a new week's shop): the last result blinks and
  its dot gets its color; the marker slides to the new week while the week's name flips over;
  the opponent's helmet slides in from the right and the name appears. It only holds back what
  the finished header shows. Week 1 blinks NEW SEASON and the marker comes in from the box's
  edge. A click or key finishes it and still does its own job (the wheel and moving the mouse
  don't). A rarity unlock popup comes first. Continued runs start with everything in place.
* **Titles** (`TitleFlip`, `blit_title`): a screen's main title flips in letter by letter in
  0.5 s, once a visit, and ends exactly where it always was. Not the main menu, panel and popup
  titles, the match scoreboard, or the champion screen.
* **Gold titles** in the offense hand wave ([match-screen.md](match-screen.md)): 0.34 s a letter,
  every 3 s, redrawing only those titles; a settled hand sleeps in between.
* **Match popups:** the result plate, the TOUCHDOWN! banner, and the perk badges
  ([match-screen.md](match-screen.md)) redraw only the field or the box, and only while they
  move. A paused replay or settled match draws nothing, except when another badge takes its
  turn.
* **Pausing** (`MotionClock.hold`): movement stops under a popup or the pause menu and goes on
  from there. The curtain between screens delays it.

## Redrawing

* The run loop skips frames when nothing changed. Input draws a frame plus one "settle"
  frame (a draw may itself fix focus or buttons); then the screen goes idle.
* Drawing that changes without input (an animation, timer, or hover delay) must ask
  `src/ui/frame_clock.py` for frames itself (`keep_drawing`, `wake_at`), whatever clock it
  was given, or the screen keeps its old picture.
* A small movement that can't change focus or buttons uses `wake_at(ms, settle=False)`:
  one frame, no settle frame. With an `area` only that part of the canvas is drawn (the
  clip is set to it), scaled, and shown, so the area must hold everything that changed.
  Drawing far from the clip is skipped with `pixel.touches`. The main menu's crowd and the
  movement below use it; between movements every idle screen sleeps, apart from a
  celebration or text that is still scrolling or blinking.
* Nothing asks for frames while the window is hidden or minimized (`frame_clock.visible`).
* The window shows the 1280x720 canvas. At that size it is copied; otherwise it is
  enlarged by a whole number without smoothing, then smoothed down, so pixels stay crisp
  and even.
* Every solid picture, not only a canvas, comes from `opaque_surface` (`src/ui/surfaces.py`) and
  has no alpha channel. A plain `pygame.Surface(size)` copies macOS's display format, which has
  one, and see-through sprite pixels then turn black. See-through pictures use `SRCALPHA`.
  `tests/test_solid_pictures.py` draws in macOS's format and fails on a new plain surface.
* Text rendered through `font_cache` is shared and never drawn onto.
* The dummy video driver hides macOS display-format bugs: check changes to presenting, surface
  caching, or card pictures in a real macOS window, and take their screenshots there.

## Menus and settings

* Esc or PAUSE [ESC] opens the same pause menu on every run screen: KEEP PLAYING,
  COLLECTION, AUDIO, RETURN TO MENU, QUIT RUN; a match adds DEPTH CHART and PLAY LOG before
  COLLECTION. QUIT RUN takes two presses within 3 seconds. Esc/BACK in AUDIO or the
  Collection return to the list with focus on that button.
* Inner popups, visible inspect panels, and a pending removal take Esc first.
* Ended runs (FIRED, ELIMINATED, CHAMPION) have no pause menu; leaving discards them.
* The main menu (`main_menu.py`) stands in a night stadium (`main_menu_art.py`: pixel art
  at the mockup grid, scaled by a whole number, the still scene cached per team): light
  towers, a crowd in both team colors, the wall, the end zone in the main color,
  goalposts, the shared turf greens in perspective, and the team helmet with its initial.
  Dark colors are lifted, a second color too close to the first is lightened, and a
  yellow, gold, or orange team gets white goalposts. The steel legs start behind the YOUR
  PROGRAM box, so they meet it at any height. A side panel holds
  the buttons in one column, all the same width (only difficulty is three small buttons on
  one row), COLLECTION under HOW TO PLAY; a save or profile message shows under YOUR
  PROGRAM. The selected
  one has the yellow ring and the still play arrow. Descriptions show only in the bottom help bar,
  which names the saved run when nothing is selected. YOUR PROGRAM shows the whole team
  name.
* The menu's movement: a few groups of fans bob up one dot in turn and the goalposts'
  ribbons wave, in a fixed pattern (no random stream). The picture changes 4 times a
  second (`STEP_MS`), one frame each; nothing else moves. It stops on any other screen
  and while the window is minimized or hidden.
* With an unfinished run the main menu leads with CONTINUE RUN, and START RUN asks before
  replacing it. An unloadable save adds ABANDON SAVE and makes START RUN confirm first.
* How to Play has a short picture section, MATCH THE SYMBOLS: same symbol STOPPED, same color SLOWED,
  other color WIDE OPEN (`MATCHES`). It shows every section whole, in a kit panel, with the
  sword, shield, and gold whistle icons beside offense, defense, and AP ideas.
* Profile name and colors change only on SAVE PROFILE. Volumes and the playtest switch
  save at once. A remembered run keeps its own team name.

## The Collection

* A full-screen look at everything a player can get: PLAYS, BONUS + SHOP, PLAYERS,
  COACHES, UPGRADES. It opens from the pause menu on every run screen and from the main
  menu, with or without a saved run. Everything is visible from the start.
* It is read-only: it never changes the run, save, profile, a random stream, or the match,
  and in a match the game stays paused under it. It never shows or hints at anything
  about the rival.
* Its lists are built from the catalogs (`collection_items.py`), never typed out again.
  Every catalog item is in exactly one tab. Special versions show once per effect, and
  player upgrades once per stat and length. PLAYERS shows the 20 perks, offense above defense,
  since any player of a side can have any of them; each says what both Transfers cost.
* Each item shows its one line with its gold tag (`football_effect_lines.py`), the same as everywhere else.
  There is no second "exact rules" text.
* The panel gives the picture, name, rarity, price, and first week, then the wording.
  Remove One Card is from week 1, since it ignores the rarity unlocks. It never shows shop
  odds. Draft and Transfer stats are the catalog's base values and say they vary. Every
  player's picture is the same size, so the names stay put from tile to tile.
* A play's or call's tile shows one lead and its symbol with no position tag; its panel shows all
  four leads, each with its position and, for a play, its football name.
* Pointing at a tile shows it; clicking it or moving to it by keyboard chooses it, so the
  panel is never empty. No scrolling: PLAYS (PLAYS + CALLS, SPECIAL VERSIONS) and COACHES (HEAD COACHES,
  SHOP COACHES) have two pages with a button each (`tab_pages`). Tab and the arrows reach the buttons;
  Page Up and Page Down turn the page.
* In a run a gold disc marks what the player has now (a count, or a check mark) and a gold
  line says it at the bottom of the panel. From the main menu nothing is marked.
* Only its title moves (the usual flip); an idle Collection draws nothing.

## One-time tips and inspect panels

* Tips never block input. GOT IT, Esc, or making the decision hides one; only one shows at
  a time; none during replays. Shown tip ids are remembered in `profile.json`
  (`seen_tips`; missing or malformed means none seen).
* A match tip takes the place of the play in the box under the field, badges included. Text beside it is whole or
  not shown: the full prompt, else its short version (`SHORT_PROMPTS`), else none. The
  strip sets the tip's width, and its buttons stay where they are.
* An inspect panel appears after a short hover or focus delay, sits beside its card, hides
  when the pointer or focus moves away or on Esc, and never takes clicks. A play, call,
  or bonus card (shop, Playbook, pile popup) shows the hand's hover boxes instead: one
  for the card and one per variant.

## How to Play

* Two pages with a button (Left and Right turn them too): THE BASICS, with MATCH THE SYMBOLS, then TRIGGER
  WORDS: every trigger with its meaning in four groups, HOW EFFECTS WORK, and BONUS CARDS.
* What every line leaves out is said once, here: a perk works only when that player leads, a pass bonus needs
  a catch, bonus cards' limit, clock, and energy, two-point tries, and that 6 power is about 1 yard
  (`POWER_PER_YARD`, from the engine's number).

## Other screens

* All effect wording has one source, `src/engine/football_effect_lines.py`, on every screen.
* The Depth Chart keeps pending upgrades separate from permanent modified stats.
* Depth Chart card backs never drop content: overflow scrolls inside the card.
* The result screen's score count-up never blocks its button. A Bye Week never shows the
  previous match or a made-up score: its BYE WEEK screen ("WEEK 07 · BYE WEEK", the record,
  NO GAME PLAYED, the tracker tile as BYE) leads to OPEN NEXT WEEK SHOP, or in week 10
  reads REGULAR SEASON COMPLETE and leads to the bracket.
* Result stat bars use each team's color only: yours on your side, the rival's on theirs
  (no run/pass colors). Team names on the result, bracket, and champion screens wrap
  whole, never shortened.
* The main button on the result, bracket, and champion screens is the green kit
  button with the still play arrow.
* Result team stats count offensive snaps only, leaving out Challenge-overturned plays and
  two-point tries.
