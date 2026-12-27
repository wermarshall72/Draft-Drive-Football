# Players, drafting, perks, and Transfers

Code: `football_player_catalog.py` (perks, values, draft and Transfer rolls),
`football_perk_context.py` (when each works), `football_estimates.py`,
`football_play_resolution.py`, `football_team_builder.py`. Wording, in one place:
`src/ui/football_player_perks.py`. Measured values:
[player-perk-balance.md](../player-perk-balance.md).

## The main rule (plan step 25)

**A player's perk works only on plays or defense calls that player leads.** Players help their
own cards. Head coaches ([shop.md](shop.md#head-coaches)) and the shop's coach upgrades
("assistant coaches" in new text) help more than one player.

## Roster

Exactly eight player positions: QB, RB, WR, O-line, D-line, linebackers,
cornerbacks, safeties. Coach and special teams are separate from those slots.

* A player is a position, three stats, and one or two perks. Any offensive player can have any
  offense perk, and any defender any defense perk. There are no player types and no perkless
  "Basic" players.
* The name is the perk and the position: "Bulldozer RB", "Clutch WR" (`player_name`). A player
  with two perks is a "Dual-Threat RB" (`TWO_PERK_NAME`); wherever that name shows, both perks do.
* A lead's power multiplier is 1 + its coach's position modifier, capped at 1.30
  (`player_contribution_modifier`).

## Drafting

* Eight picks in position order, three choices each, with three different perks
  (`draft_offer`), for the human and the AI alike.
* A perk already drafted is not offered again in that draft, so a drafted team never has one twice.
* No rerolls, and no promise that any choice fits the coach.
* **Every player trades one stat for another** (plan step 29). All start from the same base
  (`DRAFT_BASE_STATS`: 53 power, 6% Big Play, 53% stamina) and are worth the same in all, but each is
  split differently between the three (`stat_split`). The split is rolled fresh for every offer of
  every run, on the draft's own stream, and has nothing to do with the perk or position.
  * The three choices at a pick point in three evenly spread directions, so each is best at something
    else. How far a split goes is rolled too.
  * What a point of power trades for is each side's measured rate (`StatTrade`,
    [big-play-balance.md](../big-play-balance.md)): 1.5% Big Play or 8% stamina on offense, 1% or 6% on
    defense. An offensive player's split is 3 to 3.6 power long, a defender's 3.5 to 4.5.
  * So a drafted player has about 49-57 power, 1-11% Big Play, and 19-87% stamina.
  * `stat_leans` says which stats are strong and which weak, for the draft's marks.
* AI drafting: [ai.md](ai.md).

## The 20 perks

"This play" is one the player leads; "this call" is one they lead, for the whole drive. Values are
starting points until plan step 33.

| Offense perk | Rule |
|---|---|
| Bulldozer | Runs gain 2 yards more |
| Sky High | Completed passes gain 2 yards more |
| Broken Record | +3 yards for each time in a row this play was just run this drive, up to +6 |
| Wild Card | +2 yards on a play not run yet this drive (the drive's first play counts) |
| Spark Plug | A first down draws 1 card (a touchdown doesn't) |
| Moneybags | +1 yard for every 2 unspent AP, up to +4 |
| Clock Killer | Uses 12 more seconds while ahead (not on an incompletion or in overtime) |
| Clutch | +6 yards on 4th down |
| Iron Man | Leading never costs energy (Bruiser and Tires included) |
| Home Run | A big play is 8 points more likely, on top of the player's Big Play |

| Defense perk | Rule |
|---|---|
| Brick Wall | Rival runs gain 3 yards less |
| No-Fly | Rival passes gain 3 yards less when caught |
| Stubborn | Rival plays gain 2 yards less if this call stops the same play as last drive's |
| Shapeshifter | Rival plays gain 3 yards less if this call stops a different play than last drive's |
| Pickpocket | A 3rd down that falls short makes the rival discard 1 random card, not replaced |
| Bounty Hunter | A takeaway earns 3 AP, up to 6 a game for each player |
| Closer | Rival plays gain 3 yards less while ahead |
| Last Stand | Rival plays that start inside your 30 gain 3 yards less (the same line as Last Line) |
| Bruiser | The lead of each rival play loses 1 extra energy |
| Ball Hawk | Interceptions and fumbles are 3 points more likely |

* "Play" means one of the four plays, whoever leads it (Broken Record, Wild Card). "Last drive"
  is the team's own last defensive drive this game; with none, Stubborn and Shapeshifter do nothing.
* Yard effects are yards, never power. They join a gain only: not an incompletion, a sack, or a
  loss, and like all yards they stay inside the −5 to 25 result range.
* No perk works on a two-point try.
* A takeaway is an interception or a lost fumble, not a 4th-down stop. Bounty Hunter's AP is paid
  once, after the game (`complete_match`); a play undone by a Challenge pays nothing.
* Moneybags counts the AP left when the shop closed. It is set for the match
  (`team_a_saved_ap` / `team_b_saved_ap`).
* For a rival, whose shopping is simulated: Moneybags counts the real AP its last pretend shop
  left, and each Bounty Hunter it owns brings a flat 1 AP after every pretend game
  (`RIVAL_BOUNTY_AP`).
* Two players with the same perk (only a Transfer can cause it) each use it on their own cards.

How they run:

* Perk history (plays this drive, the last call, bounty so far) is rebuilt from match events by
  `perk_history`, never stored.
* Offense perks are in `calculate_match_play_estimate`, so resolution, YDS LIVE, and AI offense
  all see them. Defense perks count at resolution only: every blind estimate leaves them out
  ([plays.md](plays.md)).
* Every perk that works is recorded as a `FootballPerkActivation` on its event. Iron Man records
  none, since nothing happens.
* Every rival defense perk is secret ([defense.md](defense.md)).

Wording: each perk has one line with its number (`perk_line` in `football_effect_lines.py`), the same on
every screen ("RUN: +2 yards"). In a match its tag is gold while it counts on this play
([match-screen.md](match-screen.md#trigger-tags)). A rival's offense perk uses the same line from your side.

## Transfers

In the shop:

* Rare (4 AP, from the shop before week 5) and Very Rare (6 AP, from week 7) TEAM cards. Each
  position that can still take one is one item per rarity ([shop.md](shop.md)). At most one offer
  per position is visible.
* A Rare one has one random perk of its side and stats about 10% better than a drafted player
  (58 power, 7% Big Play, 58% stamina). A Very Rare one has two different perks and about 20% better
  (64 / 8% / 64%): `TRANSFER_BASE_STATS`, split at random by the same trade as a drafted player.
* The whole player is rolled on the shop RNG when offered and saved (`transfer_offers`). A perk
  may repeat one the team already has: the only way to have two of the same.

Signing:

* It asks "Are you sure you want to replace your SKY HIGH QB?" (YES/NO; NO, Esc, or a click
  outside spends nothing) and shows each new perk with its line.
* It replaces that position's player and perk for the rest of the run, drops every upgrade
  bought for the old player (permanent and pending), and makes the signed player that
  slot's starting player (`drafted_players`). The old player's Sponsor is lost too, and the
  question says so.
* One Transfer per position per run, read from the roster's `FootballPlayer.transfer`
  flag.
* Transfers wear the position's [picture](screens.md#player-pictures) in a helmet with
  their rarity's stripe (the only players of yours who wear one) and a TRANSFER ribbon. A bought
  card reads SIGNED, and its inspect panel describes only the player who joined.
* Both perks of a Very Rare one show everywhere; its shop card's title is the two perks
  ("SPARK PLUG + BULLDOZER").
* Rivals sign Transfers through their simulated shopping with the same rules.

## Paused

`football_pauses.py` is the one switch, read when used, never at import:

* `PAUSED_SHOP_COACHES`: Small Playbook ([shop.md](shop.md#paused)).
