# Retro 8-bit mockups (plan steps 18-22)

The user's approved look for the reskin, made in the "Retro 8-bit game UI mockups" chat.
The pictures are the target; the code gives exact values. Reference only: the game never
imports or runs anything here, and no test covers it.

| Picture | Code | Used in |
|---|---|---|
| all four | [retro_ui.py](retro_ui.py): palette, 5x7 font, icons, frames, buttons | step 18 |
| [coach_select_8bit_mockup.png](coach_select_8bit_mockup.png) | [ui_coach_selection.py](ui_coach_selection.py) | step 19 |
| [draft_pool_8bit_mockup.png](draft_pool_8bit_mockup.png) | [ui_draft_screen.py](ui_draft_screen.py) | step 19 |
| [shop_8bit_mockup.png](shop_8bit_mockup.png) | [ui_shop_screen.py](ui_shop_screen.py) | step 20 |
| [match_8bit_mockup.png](match_8bit_mockup.png) | [ui_match_screen.py](ui_match_screen.py) | step 21 |

The code needs Pillow (not a project dependency) and small sprite PNGs that were not saved
(`bal_off.png`, `head_QB.png`, ...), so it does not run here. The sprites are the game's own
art shrunk; use `src/ui/assets/`. `retro_ui.py` was `ui_retro_ui.py` in the original files.

## How it is drawn

Everything sits on a 640x360 grid scaled 2x with no smoothing, so **1 mockup pixel = 2 game
pixels**. Double every size and position when building it at 1280x720. A faint scanline
darkens every other output row to 86%.

## Palette

| Name | RGB | Use |
|---|---|---|
| INK | 10, 8, 22 | outlines, hard shadows, text on yellow |
| BG0 / BG1 | 18, 16, 38 / 26, 23, 54 | background top / bottom, dithered where they meet |
| PANEL | 36, 33, 74 | panel fill |
| PANEL_HI / PANEL_LO | 58, 54, 112 / 24, 22, 50 | bevel light / dark; LO is also an inset box |
| selected fill (unnamed) | 44, 38, 92 | fill of a selected card |
| WHITE / MUTED / DIM | 244, 238, 222 / 146, 140, 186 / 88, 84, 132 | text: main / secondary / off |
| YELLOW / YEL_DK | 255, 206, 60 / 196, 126, 24 | titles, selection, main button / its lower edge |
| GREEN / GREEN_DK | 92, 220, 110 / 36, 120, 60 | good, boosts |
| RED / RED_DK | 238, 76, 84 / 130, 32, 46 | bad, rival frame |
| CYAN | 88, 206, 232 | defense, partner |
| ORANGE | 255, 140, 52 | offense, power |
| TEAM / TEAM_LT / TEAM_DK | 140, 72, 236 / 190, 140, 255 / 76, 34, 140 | the profile's team color; these are one team's purple, so derive all three |

## Shapes (mockup pixels)

- **Panel** (`bevel_box`): 1 px INK outline, 2 px border, fill, 1 px light top and left, 1 px
  dark bottom and right, one notched pixel per corner. INK shadow 3 px right and down. No
  rounded corners. `side_panel` adds a 14 px TEAM_DK title strip.
- **Selected card** (`card_frame`): YELLOW border, a white top glint, raised 3 px, with the
  CURSOR arrow bouncing above it.
- **Button** (`button`): 22 px tall with a 2 px lower edge. Main: YELLOW, white top line, INK
  text, PLAY arrow. Other: PANEL_HI, MUTED text.
- **Meters** (`pip`): 5 px squares (one per 5% on coaches).
- **Empty or locked slot**: dashed DIM outline and a lock.
- **Key cap** (`keycap`): WHITE box with a MUTED lower edge and INK letters.
- **Portrait**: PANEL_LO box, dithered oval spotlight, team-colored base line.

## Font

`glyph` in retro_ui.py is a 5x7 font the mockups drew themselves (no license needed): every
letter is 6 px wide with a 1 px INK shadow (titles at scale 2, scores at 3). At 2x a letter
takes 12 game pixels, about twice today's Barlow body text. It has capitals, digits, and
`+ - % / . , : ! ? ' [ ] > < * & =` only. The game also needs
`( ) " # ; · — – ½ ± × − → ~ °`, accents in team names, and a fallback for anything else.

## Where the mockups differ from the game

The game's rules win. Do not copy these:

- The match mockup's TIMEOUTS: the game has none (those are rival card counts).
- The DRAFT / WK1-WK3 / BOWL tracker: a run is 10 weeks plus 3 playoff rounds.
- PASS in orange: in the game run is red, pass is blue, and a defense call takes the color of
  the family it stops.
- Shop borders without rarity colors: the game's show rarity.
- RISK / STAM for volatility / stamina, and shortened names, stats, and perks: sample text
  (perk wording has one source, see [docs/rules/perks.md](../../rules/perks.md)).
- "MOLLY", "YETIS", and every number: sample data.

## The user's decisions (2026-12-10)

- **Fonts:** two pixel fonts. The mockup font for titles, buttons, names, and numbers; a
  narrower pixel font for long text (rules, tooltips, How to Play).
- **Step 18 reach:** every screen gets the new colors, fonts, panels, and buttons at once, in
  today's layouts. Steps 19-22 redo the layouts.
- **Team color:** frames, title strips, and uniforms. The background and panels are the same
  indigo for everyone; yellow always means selected.
- **Scanlines:** none.
- **Run tracker:** the whole run as small dots (draft, 10 weeks, 3 playoff rounds), only the
  current stop labeled; wins turn green, losses red.
- **Icons:** keep today's power, volatility, and stamina icons; add the sword (offense) and
  shield (defense). No fist, flame, or heart.
- **Motion:** not decided (the question was skipped). Until it is, the arrow stays still.
