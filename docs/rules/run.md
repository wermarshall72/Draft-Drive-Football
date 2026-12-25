# The run: schedule, rivals, playoffs

Code: `football_controller.py`, `football_run_state.py`, `football_playoffs.py`,
`football_ai_teams.py`, `src/ui/football_champion.py`.

* `football_controller.py` exposes `FootballGameController` (its save data in
  `football_controller_save.py`) and `football_run_state.py` its immutable state views.
  Keep UI and framework dependencies out of these modules.

## Season

* Ten regular-season weeks, each after a shop. Three losses end the run immediately
  (FIRED).
* Wins, losses, and the season history stay regular-season only. A Bye Week, bought in
  a shop, skips that week when the player finishes the shop: the week is recorded as a
  BYE without a win or loss, the BYE WEEK screen shows (the run waits on
  READY_FOR_NEXT_GAME), and its OPEN NEXT WEEK SHOP opens the next week's shop. A week-10
  bye shows REGULAR SEASON COMPLETE and goes to the bracket ([shop.md](shop.md)).

## Playoffs

* Surviving week 10 seeds an eight-team, single-elimination bracket
  (`football_playoffs.py`). The human is seeded by regular-season losses (0 -> #1, 1 ->
  #2, 2 -> #3). Pairings are 1v8, 4v5, 3v6, 2v7.
* The other seven seeds are catalog AI teams drawn from the regular-season rivals the
  human played plus the run's ten reserve teams, so the field mixes rematches and new
  teams.
* Weeks 11-13 are the quarterfinal, semifinal, and championship, each preceded by the
  normal shop. A playoff loss ends the run (ELIMINATED); the title ends it (CHAMPION).
* Each round's rival gets +0.25 player power per round (`PLAYOFF_POWER_STEP`) on top of
  its shopping (provisional).
* AI-vs-AI games are decided by the bracket's own RNG (seeded from the AI seed) once the
  human's game in that round is recorded.

## Champion celebration

The CHAMPION result's primary button is CONTINUE, which opens a full-screen celebration
(`football_champion.py`): NATIONAL CHAMPIONS, the team's name and helmet over the heads of its eight players, a pixel trophy,
pixel confetti (small squares in team and gold colors, moving in whole-pixel steps from a
fixed seed) and streamers, the regular-season record, the seed, and the playoff path, with
RETURN TO MAIN MENU and VIEW BRACKET. It is presentation only, and the only one of these
screens that keeps drawing while idle (through `frame_clock`). Leaving it (or Esc) ends
the run and deletes the save. Esc on its bracket returns to it.

## Rival identities

* Cosmetic identities come from the 100-team catalog in `football_ai_teams.py` (reviewed
  in [ai-team-names.md](../ai-team-names.md)): a plural mascot name, a 2-4 letter
  abbreviation, and primary/secondary `COLOR_CHOICES` ids.
* Each run draws 20 distinct teams once at the start from its own AI-seed stream: ten
  regular-season rivals in schedule order (week n always faces team n, even if a Bye Week
  skips it) and ten playoff reserves. Teams named like the human's team or sharing its
  profile primary color are never drawn.
* Each rival is rebuilt per game from its team id ([ai.md](ai.md)), so a playoff rematch
  is the regular-season team with more weeks of shopping.
* Keep team ids stable: saves store them and rivals are seeded by them.
