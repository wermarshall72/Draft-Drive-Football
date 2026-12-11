"""One style file for the desktop UI: every typeface, font size, corner radius,
stroke width, spacing constant, and color the screens draw with.

Screens import these names and never write raw style values; geometry inside a
layout (an offset from a panel's edge) stays with its screen. Nothing here
depends on the game: values only, grouped for a reskin (plan steps 18-22):

* TYPE: the typefaces (a bundled body face and the system fallbacks) and the type
  scale. ``TEXT_n`` is every font size a screen uses; a pixel font changes the
  typefaces and remaps the scale here.
* SHAPE: ``RADIUS_n`` corner radii (0 makes panels and buttons square) and
  ``STROKE_n`` border and line widths.
* SPACING: the named gaps, pads, and margins between panels and cards.
* PALETTE: the shared navy kit that most screens draw with, the theme's fixed
  colors around the team's own two colors (``theme.py`` derives the rest), then
  per-screen colors. Values are ``pygame.Color`` objects, "#rrggbb" strings, or
  (r, g, b[, a]) tuples, exactly as the screens used them; treat every one as
  read-only.
* ILLUSTRATIONS: the main menu's drawn stadium.

The names were gathered without changing a value (plan step 17 part B), so the
numeric token names still say their current value: a reskin changes the value,
and may later rename tokens by role.
"""

from __future__ import annotations

import pygame


################################################################################
# TYPE
################################################################################

# -- Typefaces -------------------------------------------------------------------

# The bundled body face (src/ui/assets/fonts, SIL Open Font License), regular and
# semibold, and the system families tried in order where a screen uses the
# system UI font (or when the bundled file is missing).
BODY_FONT_FILE = "Barlow-Regular.ttf"
BODY_FONT_FILE_SEMIBOLD = "Barlow-SemiBold.ttf"
SYSTEM_FONT_FAMILIES = ("Avenir Next", "Arial", "Liberation Sans")


# -- Type scale: every font size in the UI (pixels) ------------------------------

TEXT_8 = 8
TEXT_9 = 9
TEXT_10 = 10
TEXT_11 = 11
TEXT_12 = 12
TEXT_13 = 13
TEXT_14 = 14
TEXT_15 = 15
TEXT_16 = 16
TEXT_17 = 17
TEXT_18 = 18
TEXT_19 = 19
TEXT_20 = 20
TEXT_21 = 21
TEXT_22 = 22
TEXT_24 = 24
TEXT_25 = 25
TEXT_26 = 26
TEXT_27 = 27
TEXT_28 = 28
TEXT_30 = 30
TEXT_32 = 32
TEXT_34 = 34
TEXT_36 = 36
TEXT_38 = 38
TEXT_40 = 40
TEXT_42 = 42
TEXT_44 = 44
TEXT_46 = 46
TEXT_48 = 48
TEXT_50 = 50
TEXT_56 = 56
TEXT_66 = 66
TEXT_72 = 72
TEXT_78 = 78
TEXT_104 = 104


################################################################################
# SHAPE
################################################################################

# -- Corner radii (pixels; 0 is square) ------------------------------------------

RADIUS_1 = 1
RADIUS_2 = 2
RADIUS_3 = 3
RADIUS_4 = 4
RADIUS_5 = 5
RADIUS_6 = 6
RADIUS_7 = 7
RADIUS_8 = 8
RADIUS_9 = 9
RADIUS_10 = 10
RADIUS_11 = 11
RADIUS_12 = 12
RADIUS_13 = 13
RADIUS_14 = 14
RADIUS_16 = 16
RADIUS_18 = 18
RADIUS_100 = 100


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
COACH_BUTTON_BOTTOM_GAP = 16


# -- Player draft ----------------------------------------------------------------

DRAFT_CARD_GAP = 12
DRAFT_ROW_GAP = 5
DRAFT_BUTTON_BOTTOM_GAP = 16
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

ROSTER_STRIP_GAP_BELOW = 10
ROSTER_TILE_GAP = 8
ROSTER_GROUP_GAP = 18  # between the offense and defense tiles


# -- Shop ------------------------------------------------------------------------

SHOP_COLUMN_GAP = 16
SHOP_SECTION_GAP = 12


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

# -- Shared navy stadium kit (match, shop, Depth Chart, Playbook, draft) ---------

STADIUM_FLARE = (190, 220, 255)  # alpha is set where it is drawn
# Stadium shell, matching the navy draft/shop/menu screens.
MATCH_CANVAS = pygame.Color("#061629")
MATCH_CANVAS_GLOW = pygame.Color("#0c2747")
MATCH_PANEL = pygame.Color("#0e2b47")
MATCH_PANEL_DEEP = pygame.Color("#0a2038")
MATCH_PANEL_HIGH = pygame.Color("#173d63")
MATCH_PANEL_EDGE = pygame.Color("#507397")
MATCH_PANEL_EDGE_SOFT = pygame.Color("#2a4a6b")
MATCH_TEXT = pygame.Color("#eef5ff")
MATCH_MUTED = pygame.Color("#a9bdd2")
MATCH_DIM = pygame.Color("#6f87a1")
MATCH_FOCUS = pygame.Color("#ffd75e")
MATCH_INK = pygame.Color("#08182b")
MATCH_DANGER = pygame.Color("#ff8a80")
MATCH_GOLD = pygame.Color("#ffd75e")
MATCH_GOOD = pygame.Color("#7ee2a0")

# Coach position modifiers (Depth Chart and coach selection): up, down, unchanged.
MODIFIER_POSITIVE = pygame.Color("#9fe4ad")
MODIFIER_NEGATIVE = pygame.Color("#ff9d98")
MODIFIER_NEUTRAL = pygame.Color("#c1cbd5")

# Neutral steel for an AI side without a catalog team (see football_ai_team_colors).
MATCH_OPPONENT = pygame.Color("#7d8ea3")
MATCH_OPPONENT_DARK = pygame.Color("#3f4d5e")

# Turf.
TURF_DARK = pygame.Color("#1f6b34")
TURF_LIGHT = pygame.Color("#257a3c")
TURF_LINE = pygame.Color("#e9f5e7")
TURF_EDGE = pygame.Color("#123f20")

# Play-line meaning is fixed: run red, pass blue, everything else grey. Each is
# drawn over a dark casing so it reads on turf and on any end-zone color.
PLAY_LINE_RUN = pygame.Color("#ff4f4f")
PLAY_LINE_PASS = pygame.Color("#45b6ff")
PLAY_LINE_OTHER = pygame.Color("#d5dbe3")
PLAY_LINE_CASING = pygame.Color("#06111f")

# Outcome text uses lighter tints of the same meanings for contrast on navy.
OUTCOME_RUN = pygame.Color("#ff6b6b")
OUTCOME_PASS = pygame.Color("#5cc2ff")
OUTCOME_OTHER = pygame.Color("#dfe5ec")

LINE_OF_SCRIMMAGE = pygame.Color("#3fa9ff")
FIRST_DOWN_LINE = pygame.Color("#ffe03d")

# One rarity palette for every screen: border and rarity text share the color.
RARITY_COLORS = {
    "common": pygame.Color("#abb6c2"),
    "uncommon": pygame.Color("#68c58a"),
    "rare": pygame.Color("#65b5ff"),
    "very_rare": pygame.Color("#c18be8"),
}


# -- Theme: the fixed colors around the team's own two colors (theme.py) ---------

THEME_INK_ON_LIGHT = "#10151b"
THEME_INK_ON_DARK = "#fffaf0"
READABLE_INK_BLACK = "#000000"
READABLE_INK_WHITE = "#ffffff"
THEME_CANVAS = "#0d1216"
THEME_CANVAS_LIFT = "#141d22"
THEME_PANEL = "#172127"
THEME_PANEL_HIGH = "#27353b"
THEME_TEXT = "#f4f3ed"
THEME_MUTED = "#a6b0b1"
THEME_BORDER = "#3a484d"
THEME_BORDER_SOFT = "#2a363b"
THEME_SHADOW = "#05090c"
THEME_DANGER = "#f06a57"


# -- Card faces: energy bars and fills -------------------------------------------

TIRED_ORANGE = pygame.Color("#ffa04d")  # a TIRED player (1½ bars or fewer)
FRESH_GREEN = pygame.Color("#9fe4ad")
REFILL_GREEN = pygame.Color("#5cff7a")  # bars a bonus card just gave back (a brief flash)
CARD_BONUS_FILL = pygame.Color("#2e343c")
CARD_TIRED_FILL = pygame.Color("#3c2618")


# -- Match field -----------------------------------------------------------------

FIELD_FLASH_GLOW = (255, 240, 170)  # alpha is set where it is drawn
FIELD_STRIPE = "#000000"
FIELD_PLAY_LINE = "#ff7a59"
FIELD_BALL_1 = "#9b5a2a"
FIELD_BALL_2 = "#c47b43"
FIELD_DROP_HINT = (255, 215, 94, 38)


# -- Match field: turnovers ------------------------------------------------------

TURNOVER_MARK = pygame.Color("#ff7a59")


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

DRIVE_BOX_GREY = "#8d99a6"


# -- Coin toss -------------------------------------------------------------------

COIN_GOLD = pygame.Color("#e8b93c")
COIN_EDGE = pygame.Color("#9c7414")
COIN_SHINE = pygame.Color("#ffe8a0")


# -- Results ---------------------------------------------------------------------

RESULT_LOSS_TONE = pygame.Color("#8fa6bf")
RESULT_FIRED_RED = pygame.Color("#d9645b")


# -- Champion celebration --------------------------------------------------------

TROPHY_GOLD_DARK = pygame.Color("#b8892b")
TROPHY_GOLD_LIGHT = pygame.Color("#fff2b8")


# -- Shop roster tiles -----------------------------------------------------------

ROSTER_TILE_LABEL = pygame.Color("#d4dce7")
ROSTER_TILE_CAPTION = pygame.Color("#97a6b8")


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

HELMET_LETTER_OUTLINE = pygame.Color("#05101f")
HELMET_MEASURE_INK = (255, 255, 255)  # any ink: the letter is only measured


# -- Opponent colors -------------------------------------------------------------

OPPONENT_DARK = "#000000"
OPPONENT_TEAM_CHIP = "#f4f3ed"


# -- Main menu -------------------------------------------------------------------

MENU_TEXT = pygame.Color("#eef5ff")
MENU_MUTED = pygame.Color("#b5c8dc")
MENU_EDGE = pygame.Color("#507397")


# -- Main menu: panels and buttons -----------------------------------------------

MENU_OVERLAY_1 = "#102e4a"
MENU_OVERLAY_2 = "#102b47"
MENU_OVERLAY_3 = "#182c40"
MENU_OVERLAY_4 = "#e29c82"
MENU_OVERLAY_5 = "#ffb4a3"
MENU_OVERLAY_6 = "#0b223c"
MENU_SAVE_NOTICE_1 = "#182c40"
MENU_SAVE_NOTICE_2 = "#e29c82"
MENU_SAVE_NOTICE_3 = "#ffb4a3"
MENU_FILL_1 = "#c2412d"
MENU_FILL_2 = "#3a2430"
MENU_FILL_3 = "#102e4a"
MENU_FILL_4 = "#0a2037"
MENU_BUTTON_1 = "#122638"
MENU_BUTTON_2 = "#8093a4"
MENU_CONTINUE_BUTTON = "#061629"


# -- Run screen ------------------------------------------------------------------

RUN_SCREEN_CANVAS = "#061629"


# -- Window ----------------------------------------------------------------------

WINDOW_LETTERBOX = (0, 0, 0)
DRAFT_PORTRAIT_BACKDROP = "#13283b"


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
