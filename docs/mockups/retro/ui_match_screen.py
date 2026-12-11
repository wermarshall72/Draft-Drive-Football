"""Retro 8-bit 'Match' mockup — shares retro_ui with coach select, draft and shop."""
import retro_ui as R
from retro_ui import *

FOOTBALL = '''...oooooo... .oo######oo. o###w#w#w##o o###wwwww##o o###w#w#w##o .oo######oo. ...oooooo...'''
SHIELD_S = SHIELD
GRASS, GRASS_DK, GRASS_LN = (58, 136, 66), (46, 116, 56), (220, 236, 214)
YETI, YETI_DK = (196, 170, 240), (150, 120, 206)

def rot_text(s, color, scale, angle):
    """Render pixel text to its own surface, then rotate (pygame.transform.rotate)."""
    tw, th = text_w(s, scale) + scale, 7 * scale + scale
    tmp = Image.new('RGBA', (tw, th), (0, 0, 0, 0))
    old = R.d; R.d = ImageDraw.Draw(tmp)
    text(0, 0, s, color, scale=scale)
    R.d = old
    return tmp.rotate(angle, expand=True)

background(skip=(0, 0, 640, 60))

# ============================ SCOREBOARD ============================
# left: Molly
bevel_box(8, 4, 226, 48, PANEL, TEAM_DK, PANEL_HI, PANEL_LO)
rect(13, 10, 32, 32, INK); rect(14, 11, 30, 30, TEAM); rect(14, 11, 30, 2, TEAM_LT); rect(14, 39, 30, 2, TEAM_DK)
text(29 - text_w('M', 3) // 2, 16, 'M', WHITE, scale=3)
text(52, 10, 'MOLLY', TEAM_LT)
text(52, 22, '0', WHITE, scale=3)
rect(11, 47, 220, 2, TEAM)
text(76, 26, 'PERKS', DIM, shadow=None)
perks = [('QB', 0), ('RB', 1), ('WR', 1), ('OL', 1), ('DL', 0), ('LB', 1), ('CB', 1), ('S', 0)]
for k, (pos, on) in enumerate(perks):
    r_, c_ = divmod(k, 4)
    x, y = 110 + c_ * 30, 10 + r_ * 17
    rect(x, y, 28, 14, INK)
    rect(x + 1, y + 1, 26, 12, GREEN_DK if on else PANEL_LO)
    if on: rect(x + 4, y + 5, 3, 3, GREEN); px(x + 4, y + 5, WHITE)
    text(x + (10 if on else 14 - text_w(pos) // 2 - 0), y + 4, pos, WHITE if on else DIM, shadow=None)

# center: clock
cx0, cw0 = 238, 164
rect(cx0 + 3, 7, cw0, 48, INK)
bevel_box(cx0, 4, cw0, 48, (14, 12, 30), PANEL_HI, PANEL_HI, PANEL_LO)
text(320 - text_w('12:00', 3) // 2, 8, '12:00', YELLOW, scale=3)
info = '1ST & 10 * BALL ON OWN 25'
text(320 - text_w(info) // 2, 32, info, WHITE, shadow=None)
sub = '1ST HALF * WEEK 01 * 0-0'
text(320 - text_w(sub) // 2, 42, sub, DIM, shadow=None)
# pause key
rect(cx0 + cw0 - 25, 8, 20, 14, INK); rect(cx0 + cw0 - 24, 9, 18, 12, WHITE); rect(cx0 + cw0 - 24, 19, 18, 2, MUTED)
rect(cx0 + cw0 - 19, 11, 2, 6, INK); rect(cx0 + cw0 - 14, 11, 2, 6, INK)

# right: Yetis
bevel_box(406, 4, 226, 48, PANEL, RED_DK, PANEL_HI, PANEL_LO)
s = Image.open('opp_helmet_big.png'); img.paste(s, (583, 10), s)
text_r(572, 10, 'YETIS', YETI)
text_r(572, 22, '0', WHITE, scale=3)
rect(409, 47, 220, 2, YETI)
# timeouts + possession
text(414, 12, 'TIMEOUTS', DIM, shadow=None)
text(414, 24, 'OFF', ORANGE, shadow=None)
for k in range(3): rect(434 + k * 7, 24, 5, 7, INK); rect(435 + k * 7, 25, 3, 5, ORANGE)
text(414, 35, 'DEF', CYAN, shadow=None)
for k in range(3):
    rect(434 + k * 7, 35, 5, 7, INK)
    rect(435 + k * 7, 36, 3, 5, CYAN if k < 2 else PANEL_LO)
icon(474, 28, FOOTBALL, (176, 98, 44), INK, WHITE)
text(489, 30, 'BALL', DIM, shadow=None)

# ============================ FIELD ============================
FY, FH = 58, 138
FX0, EZ, YD = 8, 62, 5          # endzone width, px per yard
FX1 = FX0 + EZ + 100 * YD        # right endzone start
rect(FX0 - 1, FY - 1, EZ * 2 + 100 * YD + 2, FH + 2, INK)
rect(FX0 + 2, FY + 2, EZ * 2 + 100 * YD, FH, INK)
rect(FX0 - 1, FY - 1, EZ * 2 + 100 * YD + 2, FH + 2, INK)
# grass, alternating 10-yard bands + light dither
for band in range(10):
    x = FX0 + EZ + band * 50
    rect(x, FY, 50, FH, GRASS if band % 2 == 0 else GRASS_DK)
for j in range(FY, FY + FH, 3):
    for i in range(FX0 + EZ, FX1, 6):
        if (i // 6 + j // 3) % 3 == 0: px(i + (j % 2), j, (52, 126, 60) if ((i - FX0 - EZ) // 50) % 2 == 0 else (42, 106, 50))
# endzones: diagonal pixel stripes
for side, x0, c1, c2 in (('L', FX0, TEAM, TEAM_DK), ('R', FX1, YETI, YETI_DK)):
    rect(x0, FY, EZ, FH, c1)
    for j in range(FH):
        for i in range(EZ):
            if (i + j) % 10 < 3: px(x0 + i, FY + j, c2)
lbl = rot_text('MOLLY', WHITE, 2, 90)
img.paste(lbl, (FX0 + EZ // 2 - lbl.width // 2, FY + FH // 2 - lbl.height // 2), lbl)
lbl = rot_text('YETIS', INK, 2, -90)
img.paste(lbl, (FX1 + EZ // 2 - lbl.width // 2, FY + FH // 2 - lbl.height // 2), lbl)
# goal lines + yard lines
rect(FX0 + EZ - 1, FY, 2, FH, WHITE); rect(FX1 - 1, FY, 2, FH, WHITE)
for yd in range(5, 100, 5):
    x = FX0 + EZ + yd * YD
    rect(x, FY, 1, FH, GRASS_LN if yd % 10 == 0 else (150, 196, 150))
# hash ticks every yard
for yd in range(1, 100):
    if yd % 5 == 0: continue
    x = FX0 + EZ + yd * YD
    for hy in (FY + 1, FY + 52, FY + FH - 54, FY + FH - 3):
        rect(x, hy, 1, 2, (170, 210, 170))
# yard numbers with direction arrows
for yd in range(10, 100, 10):
    n = str(yd if yd <= 50 else 100 - yd)
    x = FX0 + EZ + yd * YD
    for ny in (FY + 14, FY + FH - 30):
        text(x - text_w(n, 2) // 2, ny, n, GRASS_LN, scale=2, shadow=(30, 80, 38))
        if yd < 50: icon(x - text_w(n, 2) // 2 - 6, ny + 4, '''...# ..## .### ..## ...#''', GRASS_LN, GRASS_LN)
        if yd > 50: icon(x + text_w(n, 2) // 2 + 3, ny + 4, '''#... ##.. ###. ##.. #...''', GRASS_LN, GRASS_LN)
# first-down (yellow) and scrimmage (blue) lines
LOS = FX0 + EZ + 75 * YD
FD = FX0 + EZ + 65 * YD
rect(FD - 1, FY, 2, FH, YELLOW)
rect(LOS - 1, FY, 2, FH, CYAN)
# down marker
rect(LOS - 6, FY + 4, 13, 13, INK); rect(LOS - 5, FY + 5, 11, 11, WHITE)
text(LOS - 2, FY + 7, '1', INK, shadow=None)
# ball (with a 2-frame bob in-game)
rect(LOS - 5, FY + FH // 2 + 6, 12, 2, (30, 80, 38))
icon(LOS - 6, FY + FH // 2 - 2, FOOTBALL, (176, 98, 44), INK, WHITE)
# down & distance tag with direction arrow
ty = FY + FH - 16
icon(FD + 4, ty + 3, '''..o..... .o#ooooo o######o .o#ooooo ..o.....''', WHITE, INK, WHITE)
rect(LOS + 4, ty, 44, 12, INK); rect(LOS + 5, ty + 1, 42, 10, PANEL)
text(LOS + 6, ty + 3, '1ST&10', YELLOW, shadow=None)
for k in range(FD + 14, LOS - 2, 3): px(k, ty + 5, WHITE)

# ============================ BANNER ============================
BYY = 202
rect(11, BYY + 3, 624, 34, INK)
bevel_box(8, BYY, 624, 34, PANEL, PANEL_HI, PANEL_HI, PANEL_LO)
rect(13, BYY + 6, 3, 22, YELLOW)
text(22, BYY + 6, 'MOLLY WILL KICK OFF', WHITE, scale=2)
text(22, BYY + 23, 'MOLLY RECEIVES TO START THE 2ND HALF', MUTED, shadow=None)
text_r(624, BYY + 5, 'PICK ONE DEFENSE FOR THIS DRIVE', YELLOW)
text_r(624, BYY + 15, 'STAYS UNTIL THEY SCORE, PUNT OR TURN IT OVER', MUTED, shadow=None)
sc = 'SCOUTING: YETIS SHOW NO CLEAR LEAN'
text_r(624, BYY + 25, sc, WHITE, shadow=None)
icon(624 - text_w(sc) - 12, BYY + 25, '''.ooo.. o#w#o. o###o. .ooo#o ....oo''', CYAN)

# ============================ DECKS + HANDS ============================
HY = 242       # label row
CY0 = 254      # card top
CHH = 100
CWW = 70

def deck_panel(x, title_, ic, count_draw, count_disc, accent):
    w, h = 86, 114
    y = HY
    rect(x + 3, y + 3, w, h, INK)
    bevel_box(x, y, w, h, PANEL, TEAM_DK, PANEL_HI, PANEL_LO)
    rect(x + 3, y + 3, w - 6, 14, TEAM_DK)
    ic(x + 7, y + 6)
    text(x + 20, y + 7, title_, WHITE)
    text(x + 8, y + 21, '6 OWNED', DIM, shadow=None)
    # draw pile (stacked card backs)
    px0, py0 = x + 8, y + 32
    for k in (3, 2, 1):
        rect(px0 + k * 2, py0 - k, 30, 42, INK); rect(px0 + k * 2 + 1, py0 - k + 1, 28, 40, TEAM_DK)
    rect(px0, py0, 30, 42, INK); rect(px0 + 1, py0 + 1, 28, 40, TEAM)
    rect(px0 + 3, py0 + 3, 24, 36, TEAM_DK); rect(px0 + 4, py0 + 4, 22, 34, TEAM)
    text(px0 + 15 - text_w('M', 2) // 2, py0 + 14, 'M', WHITE, scale=2)
    # discard (empty)
    dx = x + 48
    for i in range(dx, dx + 30, 4): rect(i, py0, 2, 1, DIM); rect(i, py0 + 41, 2, 1, DIM)
    for j in range(py0, py0 + 42, 4): rect(dx, j, 1, 2, DIM); rect(dx + 29, j, 1, 2, DIM)
    text(dx + 15 - text_w('--') // 2, py0 + 18, '--', DIM, shadow=None)
    # counts
    text(px0 + 15 - text_w(str(count_draw), 2) // 2, y + 80, str(count_draw), WHITE, scale=2)
    text(px0 + 15 - text_w('DRAW') // 2, y + 98, 'DRAW', MUTED, shadow=None)
    text(dx + 15 - text_w(str(count_disc), 2) // 2, y + 80, str(count_disc), DIM, scale=2)
    text(dx + 15 - text_w('DISC') // 2, y + 98, 'DISC', DIM, shadow=None)

deck_panel(8, 'OFF DECK', lambda x, y: icon(x - 2, y, FOOTBALL, (176, 98, 44), INK, WHITE), 3, 0, ORANGE)
deck_panel(546, 'DEF DECK', lambda x, y: icon(x, y, SHIELD, CYAN), 4, 0, CYAN)

def badge_count(x, y, n):
    rect(x, y, 11, 11, INK); rect(x + 1, y + 1, 9, 9, PANEL_HI)
    text(x + 3, y + 2, str(n), WHITE, shadow=None)

# labels
text(100, HY, 'OFFENSE HAND', DIM)
badge_count(100 + text_w('OFFENSE HAND') + 5, HY - 2, 3)
text(324, HY, 'DEFENSE HAND', WHITE)
badge_count(324 + text_w('DEFENSE HAND') + 5, HY - 2, 2)
yc = 'YOUR CALL'
yx = 324 + text_w('DEFENSE HAND') + 21
rect(yx, HY - 2, text_w(yc) + 8, 11, INK); rect(yx + 1, HY - 1, text_w(yc) + 6, 9, YELLOW)
text(yx + 4, HY, yc, INK, shadow=None)

def play_card(x, y, kind, name, rows, info, state):
    """state: dim (not playable now), live, sel"""
    strip = {'RUN': (RED, RED_DK), 'PASS': (ORANGE, (140, 70, 24)), 'DEFENSE': (CYAN, (30, 96, 120))}[kind]
    dim = state == 'dim'
    sel = state == 'sel'
    if sel:
        y -= 3
        rect(x + 3, y + 4, CWW, CHH, INK)
        rect(x - 1, y - 1, CWW + 2, CHH + 2, INK); rect(x, y, CWW, CHH, YELLOW)
        rect(x + 1, y + 1, CWW - 2, CHH - 2, (44, 38, 92)); rect(x, y, CWW, 1, WHITE)
    else:
        rect(x + 3, y + 3, CWW, CHH, INK)
        rect(x, y, CWW, CHH, INK); rect(x + 1, y + 1, CWW - 2, CHH - 2, PANEL_LO)
    sc, sd = strip
    if dim: sc, sd = PANEL_HI, PANEL
    rect(x + 2, y + 2, CWW - 4, 10, sc); rect(x + 2, y + 11, CWW - 4, 1, sd)
    text(x + CWW // 2 - text_w(kind) // 2, y + 4, kind, INK if not dim else MUTED, shadow=None)
    ink = DIM if dim else WHITE
    lines = wrap(name, 11)
    ny = y + 20 - (len(lines) - 1) * 5
    for k, ln in enumerate(lines):
        text(x + CWW // 2 - text_w(ln) // 2, ny + k * 10, ln, ink, shadow=None if dim else INK)
    for k, (pos, n) in enumerate(rows):
        ry = y + 36 + k * 13
        rect(x + 3, ry, CWW - 6, 11, INK if not dim else PANEL)
        text(x + 6, ry + 2, pos, TEAM_LT if not dim else DIM, shadow=None)
        for p in range(4):
            bx = x + CWW - 29 + p * 6
            if p < n: rect(bx, ry + 3, 5, 5, GREEN if not dim else PANEL_HI)
            else: rect(bx, ry + 3, 5, 5, PANEL)
    by = y + 64
    rect(x + 2, by, CWW - 4, 26, BG0 if not dim else PANEL_LO)
    if info[0] == 'yds':
        for k, (v, lab) in enumerate((info[1], info[2])):
            mid = x + 2 + (CWW - 4) // 4 + k * (CWW - 4) // 2
            text(mid - text_w(v) // 2, by + 3, v, ink, shadow=None)
            text(mid - text_w(lab) // 2, by + 14, lab, DIM, shadow=None)
        rect(x + CWW // 2, by + 3, 1, 18, PANEL_HI)
    else:
        ls = wrap(info[1], 11)
        if len(ls) == 1:
            text(x + CWW // 2 - text_w('STOPS') // 2, by + 3, 'STOPS', DIM, shadow=None)
            text(x + CWW // 2 - text_w(ls[0]) // 2, by + 13, ls[0], CYAN, shadow=None)
        else:
            text(x + CWW // 2 - text_w('STOPS') // 2, by + 1, 'STOPS', DIM, shadow=None)
            for k, ln in enumerate(ls):
                text(x + CWW // 2 - text_w(ln) // 2, by + 10 + k * 8, ln, CYAN, shadow=None)

off_cards = [
    ('RUN', 'READ OPTION', [('QB', 4), ('OL', 4)], ('yds', ('7', 'YDS'), ('22S', 'CLK'))),
    ('PASS', 'PLAY-ACTION PASS', [('OL', 4), ('WR', 4)], ('yds', ('7', 'YDS'), ('28S', 'CLK'))),
    ('RUN', 'TOSS RUN', [('QB', 4), ('RB', 4)], ('yds', ('6', 'YDS'), ('22S', 'CLK'))),
]
for k, c in enumerate(off_cards):
    play_card(100 + k * (CWW + 3), CY0, *c, state='dim')
def_cards = [
    ('DEFENSE', 'PLAY-ACTION READ', [('S', 4), ('LB', 4)], ('stop', 'PLAY-ACTION PASS')),
    ('DEFENSE', 'DEEP COVERAGE', [('S', 4), ('CB', 4)], ('stop', 'DEEP PASS')),
]
play_card(324, CY0, *def_cards[0], state='sel')
play_card(324 + CWW + 3, CY0, *def_cards[1], state='live')
# active slot
ax = 324 + 2 * (CWW + 3)
for i in range(ax, ax + CWW, 4): rect(i, CY0, 2, 1, DIM); rect(i, CY0 + CHH - 1, 2, 1, DIM)
for j in range(CY0, CY0 + CHH, 4): rect(ax, j, 1, 2, DIM); rect(ax + CWW - 1, j, 1, 2, DIM)
icon(ax + CWW // 2 - 4, CY0 + 30, SHIELD, PANEL_HI, INK, MUTED)
text(ax + CWW // 2 - text_w('ACTIVE') // 2, CY0 + 44, 'ACTIVE', MUTED, shadow=None)
for k, ln in enumerate(['SET ON', 'DEFENSE']):
    text(ax + CWW // 2 - text_w(ln) // 2, CY0 + 56 + k * 10, ln, DIM, shadow=None)

save('match_8bit_mockup.png')
print('ok')
