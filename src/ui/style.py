"""One style file for the desktop UI: every typeface, font size, corner radius,
stroke width, spacing constant, and color the screens draw with.

Screens import these names and never write raw style values; geometry inside a
layout (an offset from a panel's edge) stays with its screen. Nothing here
depends on the game: values only, grouped for a reskin (plan steps 18-22):

* TYPE: the two pixel fonts and the type scale. ``TEXT_n`` is every font size a
  screen uses.
* SHAPE: ``RADIUS_n`` corners (0 square, 2 a notched pixel; ``pixel.rect`` draws
  them) and ``STROKE_n`` border and line widths.
* SPACING: the named gaps, pads, and margins between panels and cards.
* PALETTE: the retro palette every other color name points at, the theme's fixed
  colors around the team's own two colors (``theme.py`` derives the rest), then
  per-screen colors. Values are ``pygame.Color`` objects, "#rrggbb" strings, or
  (r, g, b[, a]) tuples, exactly as the screens used them; treat every one as
  read-only.
* ILLUSTRATIONS: the main menu's drawn stadium.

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


################################################################################
# SHAPE
################################################################################

# -- Corners (0 is square, 2 a notched pixel) ------------------------------------------

RADIUS_1 = 0
RADIUS_2 = 0
RADIUS_3 = 0
RADIUS_4 = 0
RADIUS_5 = 0
RADIUS_6 = 2
RADIUS_7 = 2
RADIUS_8 = 2
RADIUS_9 = 2
RADIUS_10 = 2
RADIUS_11 = 2
RADIUS_12 = 2
RADIUS_13 = 2
RADIUS_14 = 2
RADIUS_16 = 2
RADIUS_18 = 2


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

COACH_CARD_GAP = 12
COACH_PERK_GAP = 8
COACH_BUTTON_BOTTOM_GAP = 20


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


# -- Pause menu ------------------------------------------------------------------

PAUSE_PANEL_BOTTOM_PAD = 42
PAUSE_AUDIO_SLIDER_GAP = 18
PAUSE_AUDIO_BACK_GAP = 30


# -- Shop roster strip -----------------------------------------------------------

ROSTER_STRIP_GAP_BELOW = 8
ROSTER_TILE_GAP = 4
ROSTER_GROUP_GAP = 12  # between the offense and defense tiles


# -- Shop ------------------------------------------------------------------------

SHOP_COLUMN_GAP = 12
SHOP_SECTION_GAP = 10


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

# -- The retro palette (docs/mockups/retro/README.md) ----------------------------

INK = pygame.Color(10, 8, 22)  # outlines, hard shadows, text on yellow
BG0 = pygame.Color(18, 16, 38)  # the night field, top
BG1 = pygame.Color(26, 23, 54)  # the night field, bottom
FIELD_YARD_LINE = pygame.Color(32, 30, 66)  # its faint yard lines
PANEL = pygame.Color(36, 33, 74)
PANEL_HI = pygame.Color(58, 54, 112)  # bevel light, quiet buttons
PANEL_LO = pygame.Color(24, 22, 50)  # bevel dark, inset boxes
PANEL_EDGE = pygame.Color(90, 86, 150)  # a quiet edge that is not a team frame
SELECTED_FILL = pygame.Color(44, 38, 92)  # a selected card
WHITE = pygame.Color(244, 238, 222)
# The mockups' (146, 140, 186), lifted to read at 4.5:1 on PANEL_HI too.
MUTED = pygame.Color(170, 164, 208)
DIM = pygame.Color(88, 84, 132)  # disabled items and decoration only: too dark to read
STAR_CLEARANCE = 8  # bare sky around a background star: none touch text
YELLOW = pygame.Color(255, 206, 60)  # titles, selection, the main button
YEL_DK = pygame.Color(196, 126, 24)  # the main button's lower edge, title underlines
GREEN = pygame.Color(92, 220, 110)
GREEN_DK = pygame.Color(36, 120, 60)
RED = pygame.Color(246, 92, 98)
RED_TEXT = pygame.Color(255, 130, 132)  # RED lifted to read as text
RED_DK = pygame.Color(130, 32, 46)  # the rival's frame
BLUE = pygame.Color(88, 164, 255)  # passes
CYAN = pygame.Color(88, 206, 232)  # defense, partners
ORANGE = pygame.Color(255, 140, 52)  # offense, tired players


# -- Shared kit (match, shop, Depth Chart, Playbook, draft) ----------------------

MATCH_CANVAS = BG0
MATCH_CANVAS_GLOW = BG1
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

# Outcome text uses lighter tints of the same meanings for contrast on navy.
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
CARD_TIRED_FILL = pygame.Color(66, 36, 26)


# -- Match field -----------------------------------------------------------------

FIELD_FLASH_GLOW = (255, 240, 170)  # alpha is set where it is drawn
FIELD_STRIPE = "#000000"
FIELD_PLAY_LINE = ORANGE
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


# -- Player art: skin tones and Transfer gear ------------------------------------

SKIN_TONES = (
    (255, 213, 180), (235, 181, 139), (201, 143, 102),
    (165, 108, 73), (126, 76, 48), (91, 52, 33),
)

# Transfer gear (docs/transfers-proposal.md §6.3), drawn in code over the normal
# sprite: a gold helmet stripe and outline and a dark visor over the face opening.
TRANSFER_GOLD = (232, 186, 64)
TRANSFER_VISOR = (8, 10, 20, 236)


# -- Team helmet -----------------------------------------------------------------

HELMET_LETTER_OUTLINE = INK
HELMET_MEASURE_INK = (255, 255, 255)  # any ink: the letter is only measured


# -- Opponent colors -------------------------------------------------------------

OPPONENT_DARK = "#000000"
OPPONENT_TEAM_CHIP = "#f4f3ed"


# -- Main menu -------------------------------------------------------------------

MENU_TEXT = WHITE
MENU_MUTED = MUTED
MENU_EDGE = PANEL_EDGE


# -- Main menu: panels and buttons -----------------------------------------------

MENU_OVERLAY_1 = PANEL
MENU_OVERLAY_2 = PANEL
MENU_OVERLAY_3 = PANEL_LO
MENU_OVERLAY_4 = RED_TEXT
MENU_OVERLAY_5 = RED_TEXT
MENU_OVERLAY_6 = PANEL_LO
MENU_SAVE_NOTICE_1 = PANEL_LO
MENU_SAVE_NOTICE_2 = RED_TEXT
MENU_SAVE_NOTICE_3 = RED_TEXT
MENU_FILL_1 = RED_DK
MENU_FILL_2 = PANEL_LO
MENU_FILL_3 = PANEL_HI
MENU_FILL_4 = PANEL_LO
MENU_BUTTON_1 = PANEL_LO
MENU_BUTTON_2 = DIM
MENU_CONTINUE_BUTTON = INK


# -- Run screen ------------------------------------------------------------------

RUN_SCREEN_CANVAS = BG0


# -- Window ----------------------------------------------------------------------

WINDOW_LETTERBOX = (0, 0, 0)


################################################################################
# ILLUSTRATIONS
################################################################################

# -- Main menu stadium art (main_menu_art.py) ------------------------------------

MENU_ART_FLOODLIGHT_GLOW = (53, 144, 255)  # alpha is set where it is drawn
MENU_ART_FLOODLIGHT_1 = "#0b2241"
MENU_ART_FLOODLIGHT_2 = "#426f9a"
MENU_ART_FLOODLIGHT_3 = "#82aacc"
MENU_ART_FLOODLIGHT_4 = "#274e77"
MENU_ART_FLOODLIGHT_5 = "#081931"
MENU_ART_FLOODLIGHT_6 = "#24558a"
MENU_ART_FLOODLIGHT_7 = "#4282bb"
MENU_ART_FLOODLIGHT_8 = "#4c8fc8"
MENU_ART_FLOODLIGHT_9 = "#f0f8ff"
MENU_ART_FLOODLIGHT_10 = "#ffffff"
MENU_ART_STANDS_1 = "#091d39"
MENU_ART_STANDS_2 = "#315d8a"
MENU_ART_STANDS_3 = "#183d67"
MENU_ART_STANDS_4 = "#0a2545"
MENU_ART_STANDS_5 = "#315c82"
MENU_ART_STANDS_6 = "#1c4268"
MENU_ART_STANDS_7 = "#081a32"
MENU_ART_STANDS_8 = "#305d8b"
MENU_ART_STANDS_9 = "#5280a6"
MENU_ART_STANDS_10 = "#c8def0"
MENU_ART_STANDS_11 = "#739abc"
MENU_ART_STANDS_12 = "#638bad"
MENU_ART_STANDS_13 = "#0b1c38"
MENU_ART_CROWD_COLORS_1 = "#12375f"
MENU_ART_CROWD_COLORS_2 = "#1b416d"
MENU_ART_CROWD_COLORS_3 = "#27517f"
MENU_ART_CROWD_COLORS_4 = "#17345c"
MENU_ART_CROWD_COLORS_5 = "#335983"
MENU_ART_CROWD_COLORS_6 = "#214674"
MENU_ART_CROWD_COLORS_7 = "#364a80"
MENU_ART_CROWD_COLORS_8 = "#3b6590"
MENU_ART_FLAG_COLOR = "#6c9cce"
MENU_ART_FIELD_1 = "#123a39"
MENU_ART_FIELD_2 = "#1a514b"
MENU_ART_FIELD_3 = "#98bba9"
MENU_ART_FIELD_4 = "#4c8b7b"
MENU_ART_FIELD_5 = "#87b2a1"
MENU_ART_FIELD_6 = "#397b68"
MENU_ART_COLOR_1 = "#235d53"
MENU_ART_COLOR_2 = "#1b514c"
MENU_ART_COLOR_3 = "#07152a"
MENU_ART_COLOR_4 = "#07182d"
MENU_ART_COLOR_5 = "#10345e"
MENU_ART_HIGHLIGHT = "#dcecff"
MENU_ART_HELMET = "#0b272d"
MENU_ART_DARK = "#06142e"
MENU_ART_SHADOW = "#07152a"
MENU_ART_LIGHT = "#b5d5f4"
MENU_ART_SHINE = "#e5f5ff"
MENU_ART_FALLBACK_HELMET_1 = "#0b272d"
MENU_ART_FALLBACK_HELMET_2 = "#102f31"
MENU_ART_FALLBACK_HELMET_3 = "#050f20"
MENU_ART_FALLBACK_HELMET_4 = "#193653"
MENU_ART_FALLBACK_HELMET_5 = "#b5d5f4"
MENU_ART_FALLBACK_HELMET_6 = "#08172a"
MENU_ART_FALLBACK_HELMET_7 = "#aac6da"
MENU_ART_FALLBACK_HELMET_8 = "#304a63"
MENU_ART_FALLBACK_HELMET_9 = "#172f48"
MENU_ART_FALLBACK_HELMET_10 = "#aac3d4"
MENU_ART_FALLBACK_HELMET_11 = "#061322"
MENU_ART_FALLBACK_HELMET_12 = "#152b40"
MENU_ART_FALLBACK_HELMET_13 = "#10243b"
MENU_ART_FALLBACK_HELMET_14 = "#b8d2e3"
MENU_ART_FALLBACK_HELMET_15 = "#e9f4fa"
MENU_ART_BAR_1 = "#05101f"
MENU_ART_BAR_2 = "#829fb6"
MENU_ART_BAR_3 = "#edf7fc"
MENU_ART_BAR_4 = "#ffffff"
MENU_ART_STADIUM_1 = "#102d50"
MENU_ART_STADIUM_2 = "#061629"

# -- the run tracker ---------------------------------------------------------------
TRACKER_DOT = 8
TRACKER_STEP = 18
TRACKER_GROUP_GAP = 8
# The shop's bigger tracker (centered in its header).
TRACKER_BIG_DOT = 10
TRACKER_BIG_STEP = 24
TRACKER_BIG_GROUP_GAP = 12
