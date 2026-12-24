# CFB Auto-Battler

## Run the desktop shell

From the project directory, launch the resizable Pygame shell with:

```sh
python -m src.desktop
```

On macOS you can instead double-click `play.command`. It needs
[uv](https://docs.astral.sh/uv/), which sets up Python and pygame by itself.

If no team profile exists, choose **Create Profile** from the menu,
enter a team name, and choose different primary and secondary colors. Use
**Settings** to edit an existing profile. Changes are saved only when you
select **Save Profile**; canceling leaves the saved profile unchanged. If a
profile cannot be loaded, the desktop does not overwrite it.
Start an offline run by choosing a local AI difficulty, selecting a coach, and
drafting one player at each of the eight positions. Each season week opens
with a shop visit with 12 new Action Points shared across its sections; unspent points
carry over to the next shop. **Next Day** rerolls the offers for 1 AP, then 2, then 3, and
starts at 1 again each shop. Call offensive plays and one defense call per
drive during matches. Three losses end the run; surviving all ten regular-season weeks (a
Bye Week can skip one without a game)
earns a seed in an eight-team, single-elimination playoff bracket, with a shop
before each round. One playoff loss ends the run; three wins take the title.
New players can open **How to Play** from the main menu for a one-page summary
of the run, the shop, offense vs defense, downs, players, and coaches. Small
one-time tips also appear the first time you shop, call a play, pick a defense,
reach 4th down, or score a touchdown; **Settings > Reset Tips** shows them again.

Each coach pair shows both coaches' team-colored portraits and position
bonuses inline; hover a pair or use Tab / arrow keys to
highlight it, and choose a staff to lock both coaches. During the player draft,
each prospect card shows its perk first, then its stats. A perk works only on
cards that player leads. (Head coach perks are paused while they are redesigned.) Prospects use original position-specific pixel-art sprites
with separate primary, secondary, and skin-tone masks so uniforms use the saved
team colors; the highlighted prospect switches to a shared Heisman pose. Offense faces right and defense left. Enter
or Space activates the focused button. The illustrations are not portraits of
real players.
Titles, buttons, and numbers use the game's own 5x7 pixel font; long text uses
Jersey 10 by The Soft Type Project Authors (from
[Google Fonts](https://github.com/google/fonts/tree/main/ofl/jersey10)), bundled
under the SIL Open Font License 1.1. Its full license is in
`src/ui/assets/fonts/`; if the font is missing, the desktop falls back to
pygame's built-in font and logs a warning.

The active run is saved after every decision (and on Return to Menu or
quitting), so closing the game resumes on the same decision. The gameplay
flow uses the framework-independent `FootballGameController` in
`src/engine/football_controller.py`; `ProfileController` in `src/profile.py`
loads and saves the team profile for the menus.

## Save files

The team profile (`profile.json`) and the single saved run (`run.json`, plus
the previous good save in `run.backup.json`) live in the per-user app-data
folder:

- macOS: `~/Library/Application Support/Draft Drive Football/`
- Windows: `%APPDATA%\Draft Drive Football\`
- Linux: `$XDG_DATA_HOME/draft-drive-football/`, or
  `~/.local/share/draft-drive-football/` when `XDG_DATA_HOME` is unset

Set `DDF_DATA_DIR` (or pass `--data-dir` to `python -m src.desktop`) to use
another folder, e.g. for debugging. On first launch a profile from the old
`~/.cfb-auto-battler/profile.json` is copied over; the old file is kept.
Saves are readable JSON with a checksum; damaged or set-aside saves are kept
beside them with a timestamped name.

Nothing is written inside the project or install folder. A
`cfb_battler.db` left in the data folder (or `data/cfb_battler.db` in the
project folder) by the old terminal client is no longer used; the game never
touches it, and it can be deleted.

For code paths, feature ownership, and relevant tests, see the
[system map](SYSTEM_MAP.md).

## Tests

Install the project and its test dependency in your active virtual environment
with:

```sh
python -m pip install -e ".[test]"
```

This installs Pygame Community Edition, used for the desktop shell's window,
drawing, and input handling.

Run the test suite with:

```sh
python -m pytest
```
