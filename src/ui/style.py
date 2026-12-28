"""One style file for the desktop UI: every typeface, font size, corner radius,
stroke width, spacing constant, and color the screens draw with.

Screens import these names and never write raw style values; geometry inside a
layout (an offset from a panel's edge) stays with its screen. Nothing here
depends on the game: values only, grouped for a reskin (plan steps 18-22):

* TYPE: the two pixel fonts and the type scale. ``TEXT_n`` is every font size a
  screen uses.
* SHAPE: ``RADIUS_n`` corners (0 square, else rounded in 2-pixel steps;
  ``pixel.rect`` draws them) and ``STROKE_n`` border and line widths.
* SPACING: the named gaps, pads, and margins between panels and cards.
* PALETTE: the dark gray palette every other color name points at, the theme's fixed
  colors around the team's own two colors (``theme.py`` derives the rest), then
  per-screen colors. Values are ``pygame.Color`` objects, "#rrggbb" strings, or
  (r, g, b[, a]) tuples, exactly as the screens used them; treat every one as
  read-only.
* ILLUSTRATIONS: the main menu's helmet art.

The numeric token names (``TEXT_15``, ``RADIUS_9``) are the sizes from before the
retro reskin (plan step 18): the values behind them are the crisp ones.
"""

from __future__ import annotations

import pygame


################################################################################
# TYPE
################################################################################

# -- Typefaces -------------------------------------------------------------------

# The narrow pixel font for long text (src/ui/assets/fonts, SIL Open Font License).
# It is drawn unsmoothed at NARROW_POINTS (and twice that), where its dots land on
# whole pixels. Titles, buttons, names, and numbers use the 5x7 font in pixel_font.py.
NARROW_FONT_FILE = "Jersey10-Regular.ttf"
NARROW_POINTS = 19


# -- Type scale: every font size in the UI ---------------------------------------

# The value is the line height in pixels, and picks the font (pixel_font.kit_font):
# a multiple of 9 is the 5x7 font at that whole-number scale (18 = 2x, 27 = 3x),
# a multiple of 17 the narrow font at 1x or 2x. No other value draws crisply.

TEXT_8 = 17
TEXT_9 = 17
TEXT_10 = 17
TEXT_11 = 17
TEXT_12 = 17
TEXT_13 = 17
TEXT_14 = 17
TEXT_15 = 17
TEXT_16 = 18
TEXT_17 = 18
TEXT_18 = 18
TEXT_19 = 18
TEXT_20 = 18
TEXT_21 = 18
TEXT_22 = 18
TEXT_24 = 18
TEXT_25 = 18
TEXT_26 = 18
TEXT_27 = 27
TEXT_28 = 27
TEXT_30 = 27
TEXT_32 = 27
TEXT_34 = 27
TEXT_36 = 27
TEXT_38 = 27
TEXT_40 = 36
TEXT_42 = 36
TEXT_44 = 36
TEXT_46 = 36
TEXT_48 = 36
TEXT_50 = 36
TEXT_56 = 45
TEXT_66 = 54
TEXT_72 = 63
TEXT_78 = 72
TEXT_104 = 90
TEXT_120 = 108  # the TOUCHDOWN! banner


################################################################################
# SHAPE
################################################################################

# -- Corners (0 is square; 2, 4, 6 are one, two, three 2-pixel steps) ----------------

RADIUS_1 = 0
RADIUS_2 = 0
RADIUS_3 = 0
RADIUS_4 = 0
RADIUS_5 = 0
RADIUS_6 = 2
RADIUS_7 = 4
RADIUS_8 = 4
RADIUS_9 = 4
RADIUS_10 = 4
RADIUS_11 = 4
RADIUS_12 = 6
RADIUS_13 = 6
RADIUS_14 = 6
RADIUS_16 = 6
RADIUS_18 = 6


# -- Stroke widths: borders and lines (pixels) -----------------------------------

STROKE_1 = 1
STROKE_2 = 2
STROKE_3 = 3
STROKE_4 = 4
STROKE_5 = 5
STROKE_6 = 6
STROKE_7 = 7
STROKE_9 = 9
STROKE_14 = 14
STROKE_16 = 16


################################################################################
# SPACING (gaps, pads, and margins between panels and cards)
################################################################################

# -- Card faces ------------------------------------------------------------------

CARD_FACE_ROW_GAP = 4


# -- Coach pick ------------------------------------------------------------------

STAFF_CARD_GAP = 14  # between coach cards; twice this between the two sides


# -- Player draft ----------------------------------------------------------------

DRAFT_CARD_GAP = 12
DRAFT_ROW_GAP = 6
DRAFT_BUTTON_BOTTOM_GAP = 20
DRAFT_HEADING_STACK_GAP = 2


# -- Inspect panels --------------------------------------------------------------

INSPECT_PAD = 16


# -- Match layout ----------------------------------------------------------------

MATCH_MARGIN = 16
MATCH_GAP = 8


# -- Field -----------------------------------------------------------------------

FIELD_CHART_MARGIN = 16


# -- Match hand ------------------------------------------------------------------

HAND_CARD_GAP = 8
HAND_GROUP_GAP = 28


# -- Kick menu -------------------------------------------------------------------

KICK_MENU_PAD = 8


# -- Perk tray -------------------------------------------------------------------

TRAY_CHIP_GAP = 5
TRAY_ROW_GAP = 4
RIVAL_COACH_GAP = 6  # between the rival's coach chips on the scoreboard


# -- Pause menu ------------------------------------------------------------------

PAUSE_PANEL_BOTTOM_PAD = 42
PAUSE_AUDIO_SLIDER_GAP = 18
PAUSE_AUDIO_BACK_GAP = 30


# -- Shop (docs/mockups/balatro/shop-22k.png) ----------------------------------------

SHOP_COLUMN_GAP = 12  # between the three panels
SHOP_CARD_GAP = 10  # between two cards side by side
SHOP_CARD_ROW_GAP = 13
SHOP_TILE_GAP = 5  # between player tiles, and between coach tiles


# -- Collection (docs/mockups/balatro/collection-a-*.png) -----------------------------

COLLECTION_MARGIN = 24
COLLECTION_TAB_GAP = 13
COLLECTION_TILE_EDGE = 3  # a tile's rarity border
COLLECTION_LINE = 20  # one line of narrow text to the next


# -- How to Play -----------------------------------------------------------------

HOW_TO_PLAY_MARGIN = 28
HOW_TO_PLAY_COLUMN_GAP = 16
HOW_TO_PLAY_ROW_GAP = 14


# -- Settings / profile ----------------------------------------------------------

PROFILE_ROW_GAP = 14  # between GAMEPLAY rows
# Page layout at 1280x720, matching the run screens (How to Play's margins).
PROFILE_MARGIN = 28
PROFILE_FOOTER_BOTTOM_GAP = 22  # below the footer, as in the shop (656 + 42 = 698)
PROFILE_GAP = 20  # between cards
PROFILE_PAD = 22  # inside cards (lines up with the card headings)
PROFILE_SWATCH_GAP = 8
PROFILE_ERROR_FOOTER_GAP = 12  # between the error banner and SAVE PROFILE / CANCEL
PROFILE_ERROR_COLUMN_GAP = 8  # the least room kept below the right column's last card


# -- Stat icons ------------------------------------------------------------------

STAT_ICON_GAP = 2


################################################################################
# PALETTE
################################################################################

# -- The dark gray palette (docs/mockups/balatro/, plan step 22J) ----------------

INK = pygame.Color(20, 24, 27)  # shadows, text shadows, text on yellow
BG0 = pygame.Color(36, 42, 46)  # the match screen's plain gray, and the veil's
BG1 = pygame.Color(28, 33, 37)  # empty slots
PANEL = pygame.Color(50, 57, 63)  # boxes
PANEL_HI = pygame.Color(66, 77, 84)  # portraits, tiles, and quiet marks on a box
PANEL_LO = pygame.Color(30, 35, 39)  # wells: stats, perks, card bodies
PANEL_EDGE = pygame.Color(88, 101, 109)  # a thin quiet outline
SELECTED_FILL = pygame.Color(60, 68, 75)  # a selected card
WHITE = pygame.Color(250, 250, 246)
MUTED = pygame.Color(180, 191, 197)
DIM = pygame.Color(112, 124, 132)  # disabled items and decoration only: too dark to read
YELLOW = pygame.Color(255, 200, 72)  # titles, selection, keyboard focus
YEL_DK = pygame.Color(196, 126, 24)  # title underlines
GREEN = pygame.Color(92, 220, 124)
GREEN_DK = pygame.Color(36, 120, 74)
RED = pygame.Color(240, 88, 82)  # runs, losses: marks and bars, never text
RED_TEXT = pygame.Color(255, 134, 128)  # RED lifted to read as text
RED_DK = pygame.Color(150, 48, 48)
BLUE = pygame.Color(92, 168, 255)  # passes
CYAN = pygame.Color(98, 206, 232)  # defense
ORANGE = pygame.Color(255, 150, 56)  # offense, tired players

# The turf behind every screen but the match, and text drawn right on it.
TURF_BACK = (pygame.Color(44, 88, 62), pygame.Color(40, 82, 57))  # its two stripes
TURF_BACK_LINE = pygame.Color(53, 98, 71)
TURF_BACK_HASH = pygame.Color(50, 95, 68)
TURF_BACK_TEXT = pygame.Color(228, 238, 230)


# -- Buttons: one color per job, the same on every screen (plan step 22J) --------

BUTTON_ROLES = {
    "go": pygame.Color(52, 168, 112),  # moves the player forward
    "spend": pygame.Color(240, 150, 34),  # spends AP
    "open": pygame.Color(52, 132, 220),  # opens or changes a view
    "back": pygame.Color(88, 101, 109),  # Pause, Back, Close, Cancel
    "danger": pygame.Color(222, 72, 66),  # quits, abandons, deletes
}
BUTTON_OFF = pygame.Color(44, 51, 56)  # any disabled button
BUTTON_OFF_TEXT = DIM
BUTTON_TEXT = WHITE
BUTTON_FOCUS = YELLOW  # the ring around the focused button, and a toggle that is on
BUTTON_HOVER_LIFT = 0.16  # how far a hovered button blends toward white


# -- Shared kit (match, shop, Depth Chart, Playbook, draft) ----------------------

MATCH_CANVAS = BG0
MATCH_PANEL = PANEL
MATCH_PANEL_DEEP = PANEL_LO
MATCH_PANEL_HIGH = PANEL_HI
MATCH_PANEL_EDGE = PANEL_EDGE
MATCH_PANEL_EDGE_SOFT = PANEL_HI
MATCH_TEXT = WHITE
MATCH_MUTED = MUTED
MATCH_DIM = DIM
MATCH_FOCUS = YELLOW
MATCH_INK = INK
MATCH_DANGER = RED_TEXT
MATCH_GOLD = YELLOW
COLLECTION_HOVER = WHITE  # the ring around the Collection tile being pointed at
MATCH_GOOD = GREEN

# Coach position modifiers (Depth Chart and coach selection): up, down, unchanged.
MODIFIER_POSITIVE = GREEN
MODIFIER_NEGATIVE = RED_TEXT
MODIFIER_NEUTRAL = MUTED

# Neutral steel for an AI side without a catalog team (see football_ai_team_colors).
MATCH_OPPONENT = pygame.Color("#7d8ea3")
MATCH_OPPONENT_DARK = pygame.Color("#3f4d5e")

# Turf.
TURF_DARK = pygame.Color(30, 94, 44)
TURF_LIGHT = pygame.Color(38, 112, 50)
TURF_LINE = pygame.Color(220, 236, 214)
TURF_EDGE = INK

# Play-line meaning is fixed: run red, pass blue, everything else grey. Each is
# drawn over a dark casing so it reads on turf and on any end-zone color.
PLAY_LINE_RUN = RED
PLAY_LINE_PASS = BLUE
PLAY_LINE_OTHER = pygame.Color(206, 202, 222)
PLAY_LINE_CASING = INK

# Outcome text uses lighter tints of the same meanings for contrast on gray.
OUTCOME_RUN = RED_TEXT
OUTCOME_PASS = pygame.Color(112, 184, 255)
OUTCOME_OTHER = WHITE

LINE_OF_SCRIMMAGE = CYAN
FIRST_DOWN_LINE = YELLOW

# One rarity palette for every screen: border and rarity text share the color.
RARITY_COLORS = {
    "common": pygame.Color("#abb6c2"),
    "uncommon": pygame.Color("#68c58a"),
    "rare": pygame.Color("#65b5ff"),
    "very_rare": pygame.Color("#c18be8"),
}


# -- Theme: the fixed colors around the team's own two colors (theme.py) ---------

THEME_INK_ON_LIGHT = INK
THEME_INK_ON_DARK = WHITE
READABLE_INK_BLACK = "#000000"
READABLE_INK_WHITE = "#ffffff"
THEME_CANVAS = BG0
THEME_CANVAS_LIFT = BG1
THEME_PANEL = PANEL
THEME_PANEL_HIGH = PANEL_HI
THEME_TEXT = WHITE
THEME_MUTED = MUTED
THEME_BORDER = PANEL_EDGE
THEME_BORDER_SOFT = PANEL_HI
THEME_SHADOW = INK
THEME_DANGER = RED_TEXT


# -- Card faces: energy bars and fills -------------------------------------------

TIRED_ORANGE = ORANGE
FRESH_GREEN = GREEN
REFILL_GREEN = pygame.Color(176, 255, 188)
CARD_BONUS_FILL = PANEL_LO
# The color of a card's title band: red for runs, blue for passes (a defense call takes the
# color of the play it stops), teal for bonus cards, gray for shop services.
CARD_RUN_ART = pygame.Color(232, 84, 76)
CARD_PASS_ART = pygame.Color(52, 132, 220)
CARD_RUN_DARK = pygame.Color(122, 34, 36)  # ... and the darker shade behind the player
CARD_PASS_DARK = pygame.Color(22, 62, 122)
MATCHUP_BEATS = pygame.Color(24, 122, 58)  # a defense card's boxes: the play it beats ...
MATCHUP_LOSES = pygame.Color(150, 40, 38)  # ... and the two that beat it
ROCKET_FLAME = pygame.Color(255, 200, 72)
UPGRADE_NEXT_GAME = pygame.Color(255, 200, 72)  # a player upgrade's symbol and words, by how long it lasts
UPGRADE_WHOLE_RUN = pygame.Color(88, 172, 255)
UPGRADE_WHOLE_RUN_DISC = pygame.Color(38, 120, 222)
TIRED_LEAD_SHADE = (165, 165, 165, 255)  # a TIRED lead: gray, and this much of its light
CARD_BONUS_ART = pygame.Color(40, 116, 126)
COACH_SLOT = pygame.Color(64, 196, 188)  # the frame and tab of the shop's assistant coach slot
CARD_SERVICE_ART = pygame.Color(88, 101, 109)
CARD_BONUS_DARK = pygame.Color(12, 66, 68)  # the darker shades behind their pictures
CARD_SERVICE_DARK = pygame.Color(42, 48, 54)
CARD_BAND_EDGE = 0.82  # the title band's bottom line, this much of its color
# A situation tag's words (the active call's label on the field): gold while its effect
# applies on the current snap, dim while it doesn't, plain outside a match.
CARD_TAG_ON = YELLOW
CARD_TAG_OFF = MUTED
CARD_TAG_PLAIN = WHITE
# A trigger tag (effect_tags.py): gold, or gray in a match while its effect doesn't count.
TRIGGER_ON, TRIGGER_ON_TEXT = YELLOW, INK
TRIGGER_OFF, TRIGGER_OFF_TEXT = pygame.Color("#59666d"), pygame.Color("#c3ccd0")
VARIANT_REST_GRAY = 150  # a muted variant: this much gray over it (0-255) ...
VARIANT_REST_SHADE = 205  # ... and its brightness


# -- Match field -----------------------------------------------------------------

FIELD_FLASH_GLOW = (255, 240, 170)  # alpha is set where it is drawn
FIELD_BALL_1 = "#9b5a2a"
FIELD_BALL_2 = "#c47b43"
FIELD_DROP_HINT = (255, 215, 94, 38)


# -- Match field: turnovers ------------------------------------------------------

TURNOVER_MARK = ORANGE


# -- Match scoreboard ------------------------------------------------------------

SCOREBOARD_LACE = "#ffffff"
SCOREBOARD_TEAM_FOOTBALL = "#b5733d"
SCOREBOARD_OPPONENT_FOOTBALL = "#b5733d"


# -- Match piles -----------------------------------------------------------------

PILES_FOOTBALL = "#b5733d"
PILES_STACK_EDGE = "#ffffff"


# -- Kick menu -------------------------------------------------------------------

KICK_MENU_SHADOW = (0, 0, 0)


# -- Rival drive box -------------------------------------------------------------

DRIVE_BOX_GREY = MUTED


# -- Coin toss -------------------------------------------------------------------

COIN_GOLD = pygame.Color("#e8b93c")
COIN_EDGE = pygame.Color("#9c7414")
COIN_SHINE = pygame.Color("#ffe8a0")


# -- Results ---------------------------------------------------------------------

RESULT_LOSS_TONE = MUTED
RESULT_FIRED_RED = RED_TEXT


# -- Champion celebration --------------------------------------------------------

TROPHY_GOLD_DARK = pygame.Color("#b8892b")
TROPHY_GOLD_LIGHT = pygame.Color("#fff2b8")


# -- Shop: the SHOP sign, the Sponsor badge, and the Payday disc -----------------------

SIGN_BULB_ON = YELLOW
SIGN_BULB_OFF = (44, 50, 54)
GOLD_DISC = YELLOW
GOLD_DISC_SHINE = (255, 226, 130)


# -- Movement (plan step 22L): times in ms, distances in game pixels ---------------------

MOTION_FRAME_MS = 33  # the ball and the ripple draw about 30 frames a second
# A screen's title flips in letter by letter when the screen opens.
TITLE_FLIP_MS = 500  # the whole title
TITLE_LETTER_MS = 200  # one letter's flip
# Cards: the hovered one eases up and down; now and then a wave runs across the others.
CARD_LIFT_MS = 100
RIPPLE_FIRST_MS = 3000  # the first wave, after the cards come to rest
RIPPLE_EVERY_MS = 6000
RIPPLE_CARD_MS = 420  # one card up and down
RIPPLE_HEIGHT = 6  # shop cards
RIPPLE_HEIGHT_SMALL = 4  # head coaches, draft candidates, the match hand
RIPPLE_ACROSS = 130 / 220  # how much later a card starts, per pixel to the right ...
RIPPLE_DOWN = 130 / 173  # ... and per pixel down
# A gold card title's wave (plan step 25): its lead's perk works on this play.
TITLE_WAVE_EVERY_MS = 3000
TITLE_WAVE_LETTER_MS = 340  # one letter up and down
TITLE_WAVE_STEP_MS = 45  # how much later the next letter starts
TITLE_WAVE_HEIGHT = 3
# The SHOP sign's ball: a tight spiral in a shallow arc, over bulbs that flash white.
BALL_EVERY_MS = 8000
BALL_FLIGHT_MS = 1100
BALL_SPIN_MS = 440  # one turn of the laces
BALL_LENGTH = 17  # half its length and half its width
BALL_WIDTH = 9
BALL_LOW = 36  # the arc's height on the sign: at its ends ...
BALL_ARC = 24  # ... and how far it climbs
BALL_GLOW = 70  # how far behind the ball bulbs still glow
BALL_LIGHT = pygame.Color(217, 138, 74)
BALL_LEATHER = pygame.Color(176, 96, 44)
BALL_SHADE = pygame.Color(125, 63, 28)
SIGN_BULB_HOT = (255, 255, 255)
SIGN_BULB_WARM = (120, 96, 50)  # an unlit bulb beside the ball
# The shop's opening, in the header: when each part starts and ends.
OPENING_BLINK_MS = 120  # the last result blinks ...
OPENING_DOT_MS = 240  # ... its dot gets its color ...
OPENING_SLIDE_MS = (600, 1050)  # ... the marker slides and the week flips ...
OPENING_HELMET_MS = (1100, 1500)  # ... the helmet slides in ...
OPENING_NAME_MS = (1500, 1750)  # ... then the name appears
OPENING_HELMET_FROM = 200  # how far right the helmet starts
OPENING_MS = 2000  # the first ball flies then


# -- Match popups (plan step 22M): the result plate, the touchdown banner, the perk
# badges, and the replay's PAUSE. Times in ms, sizes in game pixels --------------------

PLATE_FLIP_MS = 250  # the plate flips open once the play's arrow is drawn
PLATE_SIZE_STEPS = ((5, TEXT_56), (10, TEXT_40))  # up to this many letters: the size ...
PLATE_SIZE_LONG = TEXT_28  # ... and for longer words
PLATE_HEIGHT = 54
PLATE_PAD = 16  # beside the letters
PLATE_RISE = 68  # its middle above the arrow's lane
PLATE_SHADOW = 4
PLATE_PERK_HEIGHT = 16  # what the perk's line adds to it
PLATE_PERK_SIZE = TEXT_14
PLATE_PERK_NAME = YELLOW
PLATE_PERK_EFFECT = WHITE
PLATE_LEAD_SIZE = TEXT_28  # the play's offensive lead before the result
PLATE_LEAD_COLOR = YELLOW
PLATE_LEAD_GAP = 12
PLATE_FACE = 46  # their face's width
PLATE_FACE_WELL = PANEL_HI
PLATE_FRAME = PANEL_EDGE
PLATE_FILL = PANEL_LO
PLATE_SCORE = YELLOW
PLATE_TURNOVER = ORANGE
PLATE_OTHER = WHITE
BANNER_HEIGHT = 112
BANNER_RULE = 5  # its top and bottom lines
BANNER_TAG_HEIGHT = 24  # the perk's tag under it
BANNER_FILL = (20, 24, 27, 209)
BANNER_OPEN_MS = 170  # the band opens ...
BANNER_LETTERS_MS = 50  # ... its first letter starts to flip ...
BANNER_LETTER_MS = 150  # ... each takes this long ...
BANNER_LANDED_MS = 400  # ... and the last has landed, all from the end of the arrow
BANNER_STAY_MS = 1500  # then it closes to a plate, this long after the arrow
BADGE_FROM_MS = 650  # a perk's badge slides in, from the play's start ...
BADGE_SLIDE_MS = 180
BADGE_SLIDE = 20
BADGE_QUICK_FROM_MS = 100  # in a replay it comes almost at once, with a short slide ...
BADGE_QUICK_SLIDE_MS = 120
BADGE_QUICK_SLIDE = 8
BADGE_TURN_MS = 1500  # ... and gives way to the next after this long (a replayed play splits its time)
BADGE_GAP = 22  # from the play's name to its badge
BADGE_NEXT_GAP = 10  # between two badges, and to the "1/2"
BADGE_PICTURE = (44, 42)
BADGE_TEXT_LEFT = 60
BADGE_TEXT_RIGHT = 16
BADGE_FRAME = YELLOW
BADGE_FILL = PANEL_LO


# -- Shop roster tiles -----------------------------------------------------------

ROSTER_TILE_LABEL = WHITE
ROSTER_TILE_CAPTION = MUTED


# -- Shop roster tiles: glass ----------------------------------------------------

# Translucent grey glass over the stadium backdrop.
ROSTER_TILE_GLASS = (150, 160, 174)
ROSTER_TILE_EDGE = (205, 214, 226)


# -- Shop roster tiles: masks ----------------------------------------------------

ROSTER_TILE_GLOSS = (255, 255, 255)  # alpha is set where it is drawn
ROSTER_TILE_MASK = (255, 255, 255, 255)
ROSTER_TILE_SHADOW = (0, 0, 0, 52)


# -- Transfers -------------------------------------------------------------------

TRANSFER_STAT_ARROW = "#7ee08f"


# -- Player art -------------------------------------------------------------------

# Only seen under a helmet: a drafted player has his perk head's own skin.

SKIN_TONES = (
    (255, 213, 180), (235, 181, 139), (201, 143, 102),
    (165, 108, 73), (126, 76, 48), (91, 52, 33),
)


# -- Team helmet -----------------------------------------------------------------

HELMET_LETTER_OUTLINE = INK
HELMET_MEASURE_INK = (255, 255, 255)  # any ink: the letter is only measured


# -- Opponent colors -------------------------------------------------------------

OPPONENT_DARK = "#000000"
OPPONENT_TEAM_CHIP = "#f4f3ed"


# -- Main menu -------------------------------------------------------------------

MENU_TEXT = WHITE
MENU_MUTED = MUTED


# -- Run screen ------------------------------------------------------------------

RUN_SCREEN_CANVAS = BG0


# -- Window ----------------------------------------------------------------------

WINDOW_LETTERBOX = (0, 0, 0)


# -- Practice match (practice_*.py; docs/mockups/simpler/) -------------------------

# A special card's color: its foot (white words read on each) and, darker, its picture's pattern.
PRACTICE_GROWS = pygame.Color(30, 122, 54)
PRACTICE_COPIES = pygame.Color(16, 114, 122)
PRACTICE_REPEAT = pygame.Color(178, 48, 122)
PRACTICE_SWITCH = pygame.Color(72, 82, 170)
PRACTICE_RED_ZONE = pygame.Color(176, 36, 44)
PRACTICE_LAST_TWO = pygame.Color(166, 88, 8)
PRACTICE_WEAR_DOWN = pygame.Color(112, 74, 192)
PRACTICE_FRESH_LEGS = pygame.Color(92, 112, 20)
PRACTICE_PATTERN_SHADE = 0.6  # the pattern's back, this much of its color ...
PRACTICE_PATTERN_LIGHT = 0.22  # ... and its marks, this far toward white
PRACTICE_VEIL = (*INK[:3], 175)  # over the field behind a popup
PRACTICE_GOOD = pygame.Color(26, 112, 50)  # a matrix square: white words read on all three
PRACTICE_OK = pygame.Color(82, 92, 100)
PRACTICE_BAD = pygame.Color(168, 34, 42)
PRACTICE_BAR_OFF = PANEL_EDGE  # a stamina bar that is gone
PRACTICE_CARD_GAP = 30
# How long things show, in ms.
PRACTICE_MOVE_MS = 450  # the ball travels, on the user's plays and kicks ...
PRACTICE_RESULT_MS = 1000  # ... then the result stays
PRACTICE_RIVAL_MOVE_MS = 300  # a rival play is quicker
PRACTICE_RIVAL_RESULT_MS = 600
PRACTICE_MOMENT_MS = 1150  # STOPPED! and BEAT YOU DEEP! stay longer


################################################################################
# ILLUSTRATIONS
################################################################################

# -- Main menu stadium art (main_menu_art.py) ------------------------------------

MENU_LOGO_FOOTBALL = "#b5733d"  # the logo's pixel football
MENU_ART_HIGHLIGHT = "#dcecff"  # the helmet shell's shine
MENU_ART_HELMET_SHADE = "#07152a"  # the helmet shell's darkest shade
MENU_SKY = (pygame.Color(26, 31, 36), pygame.Color(34, 41, 47))  # the night, low part lighter
MENU_SEATS = pygame.Color(38, 45, 51)
MENU_SEATS_EMPTY = pygame.Color(50, 59, 66)  # a seat nobody is in, and the aisle steps
MENU_STEEL = pygame.Color(88, 101, 109)  # rails, light poles, the big screen's legs
MENU_CROWD_PLAIN = pygame.Color(214, 220, 222)  # fans in white
MENU_LAMP = pygame.Color(255, 236, 170)
MENU_FIELD_LINE = pygame.Color(150, 188, 164)  # yard lines on the menu's field
MENU_GOALPOST = pygame.Color(255, 200, 72)
MENU_GOALPOST_WHITE = pygame.Color(240, 244, 245)  # for yellow and gold teams

# -- Coach upgrade pictures (coach_upgrade_art.py, plan step 22K) ----------------

UPGRADE_ART_INK = (18, 20, 28)
UPGRADE_ART_WHITE = (250, 250, 246)
UPGRADE_ART_PAPER = (240, 236, 222)
UPGRADE_ART_STEEL = (176, 190, 204)
UPGRADE_ART_IRON = (96, 108, 124)
UPGRADE_ART_GOLD = (250, 192, 58)
UPGRADE_ART_ORANGE = (242, 142, 40)
UPGRADE_ART_RED = (226, 66, 60)
UPGRADE_ART_BLUE = (48, 122, 214)
UPGRADE_ART_GREEN = (46, 160, 104)
UPGRADE_ART_LIME = (92, 208, 120)
UPGRADE_ART_SKY = (104, 186, 240)
UPGRADE_ART_WOOD = (140, 84, 46)
UPGRADE_ART_LEATHER = (150, 78, 40)
UPGRADE_ART_PLUM = (88, 66, 140)
UPGRADE_ART_TEAL = (34, 112, 124)
UPGRADE_ART_SHADE = (20, 16, 50)
UPGRADE_ART_WEDGE = (250, 178, 170)
UPGRADE_ART_FRAME = (206, 222, 236)
UPGRADE_ART_REEL_HOLE = (44, 50, 62)
UPGRADE_ART_LUNG = (108, 172, 224)
UPGRADE_ART_LUNG_LINE = (52, 100, 156)
UPGRADE_ART_SIGN_EDGE = (255, 214, 150)
UPGRADE_ART_RIVET = (160, 106, 20)
UPGRADE_ART_SPINE = (28, 78, 150)
UPGRADE_ART_BLADE = (206, 218, 228)
UPGRADE_ART_BLADE_SHADE = (150, 166, 184)
UPGRADE_ART_GRIP = (84, 46, 24)
UPGRADE_ART_MORTAR = (206, 196, 184)
UPGRADE_ART_CHEST_DARK = (62, 34, 22)
UPGRADE_ART_CHEST_FRONT = (172, 106, 58)
UPGRADE_ART_CHEST_LINE = (130, 74, 38)
UPGRADE_ART_SHINE = (255, 244, 200)
UPGRADE_ART_CALENDAR_DAY = (204, 200, 188)
UPGRADE_ART_BRICKS = ((204, 84, 62), (188, 70, 52), (218, 102, 74))


# -- the run tracker ---------------------------------------------------------------
TRACKER_DOT = 8
TRACKER_STEP = 18
TRACKER_GROUP_GAP = 8
