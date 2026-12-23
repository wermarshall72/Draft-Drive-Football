"""The Collection's plain sentences: what each item does for you, in about 15 words.

Keyed by the item's stable key (``collection_items.CollectionItem.key``). The exact rules
under a sentence are the game's own text and never live here. ``AS_DESCRIBED`` marks an
item whose own description is already short and plain: it is shown once.

Each sentence is checked against the engine by hand when its rule changes;
tests/test_collection_items.py checks that none is missing and that every number in one
is in the item's catalog rules.
"""

from __future__ import annotations

AS_DESCRIBED = None

PLAY_SENTENCES: dict[str, str | None] = {
    "play:toss_run": "A run to the edge: solid yards, but it sometimes loses ground.",
    "play:read_option": "Gains the most of the three runs, but loses the most when stopped.",
    "play:rb_run": "The safest run: it loses yards and fumbles least often.",
    "play:screen_pass": "The safest pass: caught most often and intercepted least.",
    "play:pa_pass": "Riskier than a Screen Pass, with a better chance of a long gain.",
    "play:deep_pass": "Your biggest gains, but it falls incomplete and is intercepted most often.",
    "scheme:short_pass": "Stops the rival's Toss Runs until their drive ends.",
    "scheme:medium_pass": "Stops the rival's Options until their drive ends.",
    "scheme:rb_run": "Stops the rival's Inside Runs until their drive ends.",
    "scheme:screen_pass": "Stops the rival's Screen Passes until their drive ends.",
    "scheme:pa_pass": "Stops the rival's Play-Action Passes until their drive ends.",
    "scheme:deep_pass": "Stops the rival's Deep Passes until their drive ends.",
    "effect:later_downs": "Its players get +5 power on 3rd and 4th down, but -5 before that.",
    "effect:two_minute": AS_DESCRIBED,
    "effect:red_zone": "Steadier results near the rival's goal line, wilder ones everywhere else.",
    "effect:comeback": AS_DESCRIBED,
    "effect:grows": "Gains 1 more yard each time you call it, until it gains nothing.",
    "effect:strong_early": AS_DESCRIBED,
    "effect:third_down": AS_DESCRIBED,
    "effect:punishes_repeats": "The rival loses 4 yards if they repeat the same kind of play.",
    "effect:stays_up": "Gets stronger with every rival play, until they make a first down.",
    "effect:first_downs": AS_DESCRIBED,
    "effect:tires": "The two rival players on each play get tired faster.",
}

BONUS_SENTENCES: dict[str, str | None] = {
    "bonus:offensive_draw": "Draw 1 extra offensive card, once per half.",
    "bonus:defensive_draw": "Draw 1 extra defense call, once per half.",
    "bonus:opponent_discard": "The rival loses 1 random defense call from their hand, once per half.",
    "bonus:offensive_draw_discard": "Draw 1 extra offensive card, and the rival loses 1 defense call.",
    "bonus:defensive_draw_discard": "Draw 1 extra defense call, and the rival loses 1 defense call.",
    "bonus:challenge": "Undo your last offensive play or failed kick, then choose again.",
    "bonus:breather": "Your whole team gets 2 stamina back; the rival gets 1.",
    "bonus:water_break": "Your whole team gets 3 stamina back; the rival gets 1.",
    "bonus:second_wind": "Your whole team gets 4 stamina back; the rival gets 1.",
    "remove-one-card": "Take 1 card out of your playbook for good.",
    "power-upgrade": "Pick 1 play or defense call: both its players get +3 power.",
    "no-tire-upgrade": "Pick 1 play or defense call: it no longer tires your players.",
    "payday:run": "Pays 1 AP right away for every 2 run plays you own.",
    "payday:pass": "Pays 1 AP right away for every 2 pass plays you own.",
    "payday:run_stop": "Pays 1 AP right away for every 2 defense calls that stop runs.",
    "payday:pass_stop": "Pays 1 AP right away for every 2 defense calls that stop passes.",
    "bye_week": "Skip this week's game, with no win and no loss.",
}

PLAYER_SENTENCES: dict[str, str | None] = {
    # QB
    "qb_rb_mesh_reader": "Your QB gets +2 power for each touchdown they help score that game.",
    "qb_rb_option_ledger": "Once per game, using 4 kinds of play in one drive draws 2 cards.",
    "qb_wr_boundary_captain": "Completed passes in the last 3:00 of a half use at most 8 seconds.",
    "qb_wr_vertical_architect": "Your QB is weaker in the 1st half and stronger after halftime.",
    "qb_oline_pocket_anchor": "Your QB gets +5 power from the 5th play of a drive on.",
    "qb_oline_silent_count": "Your QB gets +5 power in the last 2:00 of each half.",
    "transfer_qb_gunslinger": "Once per game, your QB's first turnover is erased and you keep the ball.",
    # RB
    "rb_qb_checkdown_back": "After an incomplete pass, your next RB play gains 2 more yards.",
    "rb_qb_option_keeper": "Your RB gets +1 power per first down they help make, up to +5.",
    "rb_wr_orbit_runner": "Completed Screen Passes have a 25% chance of 8 extra yards, once per half.",
    "rb_wr_slot_outlet": "Once per drive, a Screen Pass that makes a first down returns to your hand.",
    "rb_oline_gap_runner": "Your Inside Runs gain 1 or 2 more yards right after another RB play.",
    "rb_oline_pull_guard_back": "Once per drive, an Inside Run that would fail gains 1 yard instead.",
    "transfer_rb_home_run_hitter": "Once per game, a Toss or Inside Run of 8 yards or more breaks away.",
    # WR
    "wr_qb_route_technician": "When your WR is on a play, the other player gets +5 power.",
    "wr_qb_vertical_threat": "Once per game, an incomplete or intercepted Deep Pass gets a second try.",
    "wr_rb_screen_outlet": "Once per half, a Screen Pass just short of a first down gets it.",
    "wr_rb_motion_receiver": "Your WR gets +8 power on their first play of each drive.",
    "wr_oline_boundary_route": "Once per game, a pass caught just short of the goal line is a touchdown.",
    "wr_oline_release_specialist": "Once per drive, a Play-Action Pass of 8+ yards swaps 1 rival defense call.",
    "transfer_wr_spotlight_receiver": "Once per game, a 3rd or 4th down incompletion becomes a first-down catch.",
    # O-line
    "oline_qb_pass_set_guard": "Once per game, an interception becomes an incomplete pass instead.",
    "oline_qb_pocket_tempo": "Once per drive, an Option that makes a first down draws 1 card.",
    "oline_rb_drive_blocker": "Your Inside Runs use 10 more seconds when you lead in the second half.",
    "oline_rb_pull_guard": "Your O-line gets +10 power on short 3rd and 4th downs.",
    "oline_wr_screen_setter": "A completed Play-Action Pass weakens the rival D-line for the rest of the drive.",
    "oline_wr_space_creator": "Drives that start inside your own 20 start 5 yards farther upfield.",
    "transfer_oline_road_grader": "Once per half, a failed short 3rd or 4th down play gets there anyway.",
    # D-line
    "dline_lb_a_gap_plug": "Your D-line gets +5 power while it has 3 or more energy bars.",
    "dline_lb_edge_setter": "Your D-line gets +8 power on the first play of each rival drive.",
    "dline_cb_contain_end": "Rival Screen Passes gain at most 6 yards when your D-line is in the call.",
    "dline_cb_rush_contain": "When you hold the rival on 3rd down, they must swap a random card.",
    "dline_s_interior_rusher": "Your chance to block rival punts, field goals, and extra points rises 8%.",
    "dline_s_stunt_tackle": "Once per drive, a rival incompletion becomes a sack for 5 yards.",
    "transfer_dline_havoc_end": "The rival's first run on 3rd or 4th down each game loses yards.",
    # Linebackers
    "lb_dline_front_fit_back": "Once per drive, holding a play to 2 yards or less draws 1 defense call.",
    "lb_dline_run_fit_captain": "After a rival run makes a first down, your linebackers get +8 power.",
    "lb_cb_nickel_rover": "Once per half, a rival who barely makes a first down comes up short.",
    "lb_cb_hook_curl_reader": "You see the rival's offensive hand whenever you pick a defense call.",
    "lb_s_robber_backer": "After a rival punt or failed 4th down, you start 5 yards farther upfield.",
    "lb_s_green_dog_blitzer": "Starts weaker, but gets +1 power after every game, with no limit.",
    "transfer_lb_film_room_backer": "The rival's first 3rd down play is stopped, whatever your defense call.",
    # Cornerbacks
    "cb_dline_edge_corner": "Rival completions use 6 more seconds when you lead in the second half.",
    "cb_dline_force_corner": "Your two defenders in the call get +3 power when your cornerbacks sit out.",
    "cb_lb_nickel_matcher": "Your cornerbacks get +8 power on the rival's 3rd downs.",
    "cb_lb_underneath_bracket": "Once per game, a rival's incomplete Screen Pass costs them a card.",
    "cb_s_deep_half_corner": "Deep Coverage holds every completed rival pass to 8 yards or less.",
    "cb_s_trail_corner": "Your other defenders get +2 power while your cornerbacks have 3+ energy bars.",
    "transfer_cb_pick_six_corner": "Your first interception of each game is returned for a touchdown.",
    # Safeties
    "s_dline_post_safety": "Once per game, a rival touchdown is stopped at your 1-yard line.",
    "s_dline_blitz_safety": "Against QB Spy, 2nd and 3rd down passes miss more but gain 2 more yards.",
    "s_lb_box_safety": "Your safeties get +10 power against Inside Runs.",
    "s_lb_robber_safety": "Once per game, a rival incompletion on 3rd or 4th down is intercepted.",
    "s_cb_boundary_safety": "Draw 1 offensive card every time your defense takes the ball away.",
    "s_cb_range_safety": "Rival field goals are as hard as kicks from 7 yards farther back.",
    "transfer_s_eraser_safety": "Once per half, a rival breakaway is caught after 10 yards.",
}

COACH_SENTENCES: dict[str, str | None] = {
    # Head coaches: the perk. Their position bonuses are listed under it.
    "head:ground_and_pound": "Your first run of each drive gains 3 more yards.",
    "head:option_spread": "Your plays on 4th down gain 1 more yard.",
    "head:air_raid": "Your first completed pass of each drive gains 3 more yards.",
    "head:pro_style": "Your completed passes on 1st down gain 2 more yards.",
    "head:balanced_offense": "No perk, but every offensive player gets 5% more power.",
    "head:run_stop": "Runs your defense call stops gain 2 fewer yards.",
    "head:pressure_blitz": "Adds 5% to the interception chance of passes your defense call stops.",
    "head:coverage": "Adds 5% to the incompletion chance of passes your defense call stops.",
    "head:ball_hawk": "Your interceptions are returned 10 yards farther.",
    "head:balanced_defense": "No perk, but every defensive player gets 5% more power.",
    # Shop coaches
    "two_minute_drill": "Your offensive players get 5% more power.",
    "front_seven_film": "Your defensive players get 5% more power.",
    "fourth_quarter_conditioning": "Your offensive players lose less power when they are tired.",
    "iron_lungs": "Your defensive players lose less power when they are tired.",
    "tempo_install": "Your plays take 10% less time off the clock.",
    "vertical_threat": "Your Deep Passes gain 10% more yards.",
    "ball_security_clinic": "Your passes are intercepted 20% less often.",
    "halftime_adjustments": "If you trail at halftime, all your players get +5 power from then on.",
    "go_for_it_coach": "Your 4th down plays gain 2 more yards and don't tire your players.",
    "next_man_up": "Your tired offensive players keep at least 75% of their power.",
    "deep_rotation": "Your tired defensive players keep at least 75% of their power.",
    "multiple_looks": "Each different kind of play in a drive adds 1 yard, up to 5.",
    "identity_offense": "Own 6 run plays or 6 pass plays, and that kind gains 2 more yards.",
    "identity_defense": "Own 6 calls that stop runs, and rival runs gain 2 fewer yards. Same for passes.",
    "special_teams_coach": "Longer kick returns, better field goals, and fewer blocked kicks.",
    "balanced_attack": "Switching between a run and a pass gains 2 more yards.",
    "keep_the_chains": "Each first down adds 1 yard to later plays that drive, up to 3.",
    "small_playbook": "Your plays gain 2 more yards while your offensive playbook has 8 cards or fewer.",
    "war_chest": "All your players get +1 power for every 5 AP you save, up to +5.",
    "win_streak": "All your players get +1 power for each win in a row, up to +5.",
    "coach_of_the_year": "All your players get +2 power for each other coach, up to +8.",
}

UPGRADE_SENTENCES: dict[str, str | None] = {
    "upgrade:power:temporary": "One player gets more power in your next game.",
    "upgrade:power:permanent": "One player gets more power for the rest of the run.",
    "upgrade:stamina:temporary": "One player keeps more power when tired in your next game.",
    "upgrade:stamina:permanent": "One player keeps more power when tired for the rest of the run.",
    "upgrade:volatility:temporary": "One player's results are steadier in your next game.",
    "upgrade:volatility:permanent": "One player's results are steadier for the rest of the run.",
    "sponsor": "One of your players brings +1 AP to every later shop.",
}

SENTENCES: dict[str, str | None] = {
    **PLAY_SENTENCES, **BONUS_SENTENCES, **PLAYER_SENTENCES, **COACH_SENTENCES, **UPGRADE_SENTENCES,
}
