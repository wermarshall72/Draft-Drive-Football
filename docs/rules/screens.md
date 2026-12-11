# Desktop screens, styles, and redrawing

Code: `src/ui/`. The desktop app is the main experience; Steam and a possible Apple app
are long-term goals.

## Styles

Desktop UI styles live only in `src/ui/style.py`: typefaces, `TEXT_n` font sizes,
`RADIUS_n`, `STROKE_n`, named spacing, every color. Screens import names, never raw
values. Geometry inside a layout stays local.

## Redrawing

* The run loop skips frames when nothing changed. Input draws a frame plus one "settle"
  frame (a draw may itself fix focus or buttons); then the screen goes idle.
* Drawing that changes without input (an animation, timer, or hover delay) must ask
  `src/ui/frame_clock.py` for frames itself (`keep_drawing`, `wake_at`), whatever clock it
  was given, or the screen keeps its old picture.
* Text rendered through `font_cache` is shared and never drawn onto.
* Headless tests can't catch macOS display-format bugs: check changes to presenting or
  surface caching in a real window.

## Menus and settings

* Esc or PAUSE [ESC] opens the same pause menu on every run screen: KEEP PLAYING, AUDIO,
  RETURN TO MENU, QUIT RUN; a match adds DEPTH CHART and PLAY LOG. QUIT RUN takes two
  presses within 3 seconds. Esc/BACK in AUDIO return to the list with focus on AUDIO.
* Inner popups, visible inspect panels, and a pending removal take Esc first.
* Ended runs (FIRED, ELIMINATED, CHAMPION) have no pause menu; leaving discards them.
* With an unfinished run the main menu leads with CONTINUE RUN, and START RUN asks before
  replacing it. An unloadable save adds ABANDON SAVE and makes START RUN confirm first.
* Profile name and colors change only on SAVE PROFILE. Volumes and the playtest switch
  save at once. A remembered run keeps its own team name.

## One-time tips and inspect panels

* Tips never block input. GOT IT, Esc, or making the decision hides one; only one shows at
  a time; none during replays. Shown tip ids are remembered in `profile.json`
  (`seen_tips`; missing or malformed means none seen).
* An inspect panel appears after a short hover or focus delay, sits beside its card, hides
  when the pointer or focus moves away or on Esc, and never takes clicks.

## Other screens

* Draft and coach perk wording each has one source (`football_player_perks.py`,
  `football_coach_perks.py`).
* The Depth Chart keeps pending upgrades separate from permanent modified stats.
* Depth Chart card backs never drop content: overflow scrolls inside the card.
* The result screen's score count-up never blocks its button. A Bye Week in week 10 never
  shows the previous match or a made-up score.
* Result team stats count offensive snaps only, leaving out Challenge-overturned plays and
  two-point tries.
