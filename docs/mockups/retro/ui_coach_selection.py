"""Retro 8-bit 'Select Your Coaches' mockup.
Drawn on a 640x360 low-res surface, then nearest-neighbour scaled x2 to 1280x720.
Every call maps 1:1 to pygame: rect -> pygame.draw.rect, px -> surf.set_at / small
pre-baked Surfaces, final scale -> pygame.transform.scale (no smoothing)."""
from PIL import Image, ImageDraw

W, H = 640, 360
img = Image.new('RGB', (W, H))
d = ImageDraw.Draw(img)

# ---- limited palette (TEAM / TEAM_LT come from the player's profile) ----
INK      = (10, 8, 22)
BG0      = (18, 16, 38)
BG1      = (26, 23, 54)
PANEL    = (36, 33, 74)
PANEL_HI = (58, 54, 112)
PANEL_LO = (24, 22, 50)
WHITE    = (244, 238, 222)
MUTED    = (146, 140, 186)
DIM      = (88, 84, 132)
YELLOW   = (255, 206, 60)
YEL_DK   = (196, 126, 24)
GREEN    = (92, 220, 110)
GREEN_DK = (36, 120, 60)
RED      = (238, 76, 84)
RED_DK   = (130, 32, 46)
TEAM     = (140, 72, 236)
TEAM_LT  = (190, 140, 255)
TEAM_DK  = (76, 34, 140)
CYAN     = (88, 206, 232)
ORANGE   = (255, 140, 52)

def rect(x, y, w, h, c): d.rectangle([x, y, x + w - 1, y + h - 1], fill=c)
def px(x, y, c): d.point((x, y), fill=c)

# ---- 5x7 bitmap font -------------------------------------------------------
G = {}
def glyph(ch, rows): G[ch] = rows.split()
glyph('A', '.###. #...# #...# ##### #...# #...# #...#')
glyph('B', '####. #...# #...# ####. #...# #...# ####.')
glyph('C', '.###. #...# #.... #.... #.... #...# .###.')
glyph('D', '####. #...# #...# #...# #...# #...# ####.')
glyph('E', '##### #.... #.... ####. #.... #.... #####')
glyph('F', '##### #.... #.... ####. #.... #.... #....')
glyph('G', '.###. #...# #.... #.### #...# #...# .####')
glyph('H', '#...# #...# #...# ##### #...# #...# #...#')
glyph('I', '.###. ..#.. ..#.. ..#.. ..#.. ..#.. .###.')
glyph('J', '..### ...#. ...#. ...#. ...#. #..#. .##..')
glyph('K', '#...# #..#. #.#.. ##... #.#.. #..#. #...#')
glyph('L', '#.... #.... #.... #.... #.... #.... #####')
glyph('M', '#...# ##.## #.#.# #.#.# #...# #...# #...#')
glyph('N', '#...# #...# ##..# #.#.# #..## #...# #...#')
glyph('O', '.###. #...# #...# #...# #...# #...# .###.')
glyph('P', '####. #...# #...# ####. #.... #.... #....')
glyph('Q', '.###. #...# #...# #...# #.#.# #..#. .##.#')
glyph('R', '####. #...# #...# ####. #.#.. #..#. #...#')
glyph('S', '.#### #.... #.... .###. ....# ....# ####.')
glyph('T', '##### ..#.. ..#.. ..#.. ..#.. ..#.. ..#..')
glyph('U', '#...# #...# #...# #...# #...# #...# .###.')
glyph('V', '#...# #...# #...# #...# #...# .#.#. ..#..')
glyph('W', '#...# #...# #...# #.#.# #.#.# #.#.# .#.#.')
glyph('X', '#...# #...# .#.#. ..#.. .#.#. #...# #...#')
glyph('Y', '#...# #...# .#.#. ..#.. ..#.. ..#.. ..#..')
glyph('Z', '##### ....# ...#. ..#.. .#... #.... #####')
glyph('0', '.###. #...# #..## #.#.# ##..# #...# .###.')
glyph('1', '..#.. .##.. ..#.. ..#.. ..#.. ..#.. .###.')
glyph('2', '.###. #...# ....# ...#. ..#.. .#... #####')
glyph('3', '####. ....# ....# .###. ....# ....# ####.')
glyph('4', '...#. ..##. .#.#. #..#. ##### ...#. ...#.')
glyph('5', '##### #.... ####. ....# ....# #...# .###.')
glyph('6', '.###. #.... #.... ####. #...# #...# .###.')
glyph('7', '##### ....# ...#. ..#.. .#... .#... .#...')
glyph('8', '.###. #...# #...# .###. #...# #...# .###.')
glyph('9', '.###. #...# #...# .#### ....# ....# .###.')
glyph('+', '..... ..#.. ..#.. ##### ..#.. ..#.. .....')
glyph('-', '..... ..... ..... ##### ..... ..... .....')
glyph('%', '##..# ##..# ...#. ..#.. .#... #..## #..##')
glyph('/', '....# ....# ...#. ..#.. .#... #.... #....')
glyph('.', '..... ..... ..... ..... ..... .##.. .##..')
glyph(',', '..... ..... ..... ..... .##.. ..#.. .#...')
glyph(':', '..... .##.. .##.. ..... .##.. .##.. .....')
glyph('!', '..#.. ..#.. ..#.. ..#.. ..#.. ..... ..#..')
glyph('?', '.###. #...# ....# ...#. ..#.. ..... ..#..')
glyph("'", '..#.. ..#.. .#... ..... ..... ..... .....')
glyph('[', '.###. .#... .#... .#... .#... .#... .###.')
glyph(']', '.###. ...#. ...#. ...#. ...#. ...#. .###.')
glyph('>', '.#... .##.. .###. .#### .###. .##.. .#...')
glyph('<', '...#. ..##. .###. ####. .###. ..##. ...#.')
glyph('*', '..... ..... ..#.. .###. ..#.. ..... .....')
glyph('=', '..... ..... ##### ..... ##### ..... .....')
glyph(' ', '..... ..... ..... ..... ..... ..... .....')

def text_w(s, scale=1): return len(s) * 6 * scale - scale

def text(x, y, s, c, scale=1, shadow=INK):
    for pass_, col, off in ((0, shadow, scale), (1, c, 0)):
        if col is None: continue
        cx = x
        for ch in s.upper():
            rows = G.get(ch, G['?'])
            for j, row in enumerate(rows):
                for i, b in enumerate(row):
                    if b == '#':
                        rect(cx + i * scale + off, y + j * scale + off, scale, scale, col)
            cx += 6 * scale

def text_r(xr, y, s, c, **k): text(xr - text_w(s), y, s, c, **k)

# ---- pixel icons ('#' main, 'o' dark, 'w' light) ----------------------------
def icon(x, y, rows, main, dark=INK, light=WHITE):
    for j, row in enumerate(rows.split()):
        for i, b in enumerate(row):
            c = {'#': main, 'o': dark, 'w': light}.get(b)
            if c: px(x + i, y + j, c)

SWORD = '''........ww .......w#o ......w#o. .....w#o.. o...w#o... oo.w#o.... .ooo#o.... ..ooo..... .oo.oo.... oo...o....'''
SHIELD = '''oooooooo. o#w####o. o#w####o. o######o. o######o. .o####o.. ..o##o... ...oo....'''
STAR = '''....o.... ...o#o... ...o#o... oo#w##oo. o#w####o. .o####o.. .o#oo#o.. o#o..o#o. oo....oo.'''
LOCK = '''..ooo... .o...o.. .o...o.. oooooooo o#w####o o##oo##o o###o##o o######o oooooooo'''
UPDN = '''..o.....o.. .o#o....o.. o###o...o.. ..#....o#o. ..#...o###o ..#.....#.. ........#..'''
BALL = '''..oooo.. .o####o. o#w#w##o o##ww##o o#w#w##o .o####o. ..oooo..'''

# ---- frames -----------------------------------------------------------------
def bevel_box(x, y, w, h, fill, border, hi, lo, outline=INK):
    rect(x, y, w, h, outline)
    rect(x + 1, y + 1, w - 2, h - 2, border)
    rect(x + 3, y + 3, w - 6, h - 6, fill)
    rect(x + 3, y + 3, w - 6, 1, hi); rect(x + 3, y + 3, 1, h - 6, hi)
    rect(x + 3, y + h - 4, w - 6, 1, lo); rect(x + w - 4, y + 3, 1, h - 6, lo)
    # notched corners = classic 8-bit window
    for cx, cy in ((x, y), (x + w - 1, y), (x, y + h - 1), (x + w - 1, y + h - 1)):
        px(cx, cy, BG0)

def drop_shadow(x, y, w, h, off=3): rect(x + off, y + off, w, h, INK)

# ---- background: dithered night field + faint yard lines ---------------------
for y in range(H):
    for x in range(W):
        c = BG0 if y < 180 else BG1
        if 150 < y < 210 and (x + y) % 2 == 0: c = BG1  # dithered gradient band
        img.putpixel((x, y), c)
for i, yl in enumerate(range(44, H, 32)):
    for x in range(0, W, 4): rect(x, yl, 2, 1, (32, 30, 66))
# twinkles
for (sx, sy) in [(300, 8), (360, 22), (420, 6), (470, 30), (250, 26), (520, 14), (600, 40), (230, 6)]:
    px(sx, sy, MUTED); px(sx + 1, sy, DIM); px(sx - 1, sy, DIM); px(sx, sy - 1, DIM); px(sx, sy + 1, DIM)

# ---- header -----------------------------------------------------------------
text(10, 8, 'CHOOSE YOUR STAFF', YELLOW, scale=2)
rect(10, 26, text_w('CHOOSE YOUR STAFF', 2), 2, YEL_DK)
# player tag
rect(10, 32, 7, 7, INK); rect(11, 33, 5, 5, TEAM); px(12, 34, TEAM_LT)
text(21, 32, 'MOLLY', TEAM_LT)
text(21 + text_w('MOLLY') + 6, 32, '* PICK 1 PAIR FOR THE RUN', MUTED)

# run map (roguelike node chain)
mx = 360
text(mx, 5, 'RUN 01', MUTED)
nodes = ['DRAFT', 'WK1', 'WK2', 'WK3', 'BOWL']
nx = mx
for i, n in enumerate(nodes):
    cx = nx + i * 40
    if i < len(nodes) - 1:
        for k in range(cx + 9, cx + 40, 3): px(k, 21, DIM)
    if i == 0:
        rect(cx, 16, 11, 11, INK); rect(cx + 1, 17, 9, 9, YELLOW); rect(cx + 3, 19, 5, 5, WHITE)
    elif i == len(nodes) - 1:
        rect(cx, 16, 11, 11, INK); rect(cx + 1, 17, 9, 9, RED_DK); icon(cx + 1, 18, BALL, ORANGE)
    else:
        rect(cx + 1, 17, 9, 9, INK); rect(cx + 2, 18, 7, 7, PANEL_HI)
    text(cx + 5 - text_w(n) // 2, 29, n, YELLOW if i == 0 else DIM, shadow=None)

# pause key
bx = 570
bevel_box(bx, 8, 62, 18, PANEL, PANEL_HI, PANEL_HI, PANEL_LO)
text(bx + 7, 13, 'ESC', YELLOW); text(bx + 29, 13, 'PAUSE', WHITE)

# ---- left "HOW IT WORKS" panel ---------------------------------------------
LX, LY, LW, LH = 8, 50, 132, 302
drop_shadow(LX, LY, LW, LH)
bevel_box(LX, LY, LW, LH, PANEL, TEAM_DK, PANEL_HI, PANEL_LO)
rect(LX + 3, LY + 3, LW - 6, 14, TEAM_DK)
text(LX + 8, LY + 7, 'HOW IT WORKS', WHITE)

def help_item(y, ic, col, title, lines):
    icon(LX + 8, y, ic, col)
    text(LX + 22, y + 1, title, col)
    for k, ln in enumerate(lines):
        text(LX + 10, y + 14 + k * 10, ln, MUTED, shadow=None)

help_item(LY + 26, UPDN, GREEN, 'STAT BOOSTS', ['EACH COACH BUFFS', 'OR NERFS SPOTS.'])
help_item(LY + 76, STAR, YELLOW, 'COACH PERK', ['1 SPECIAL MOVE', 'PER COACH.'])
help_item(LY + 126, LOCK, RED, 'LOCKED IN', ["STAFF CAN'T BE", 'SWAPPED THIS RUN.'])

# pip legend
ly = LY + 178
rect(LX + 8, ly - 6, LW - 16, 1, PANEL_HI)
text(LX + 8, ly, 'LEGEND', DIM, shadow=None)
def pip(x, y, c, dk): rect(x, y, 5, 5, dk); rect(x, y, 4, 4, c)
pip(LX + 10, ly + 13, GREEN, GREEN_DK); text(LX + 20, ly + 12, '= +5%', GREEN, shadow=None)
pip(LX + 66, ly + 13, RED, RED_DK); text(LX + 76, ly + 12, '= -5%', RED, shadow=None)

# controls
cy = LY + 226
rect(LX + 8, cy - 6, LW - 16, 1, PANEL_HI)
def keycap(x, y, label, action):
    w = text_w(label) + 10
    rect(x, y, w, 14, INK); rect(x + 1, y + 1, w - 2, 12, WHITE); rect(x + 1, y + 11, w - 2, 2, MUTED)
    text(x + 5, y + 3, label, INK, shadow=None)
    text(x + w + 6, y + 3, action, WHITE)
keycap(LX + 10, cy + 2, 'TAB', 'NEXT PAIR')
keycap(LX + 10, cy + 22, 'ENTER', 'HIRE')
keycap(LX + 10, cy + 42, '< >', 'BROWSE')

# ---- cards -------------------------------------------------------------------
pairs = [
    dict(no='01', tag='ALL-ROUND', tagc=CYAN,
         off=('BALANCED', 'OFFENSE', 'bal_off', [('QB', 5), ('RB', 5), ('WR', 5), ('OL', 5)]),
         de=('BALL-HAWK', '', 'hawk', [('SAF', 20), ('LB', -10), ('CB', 0), ('DL', 10)]),
         perks=[('OFF', 'NO PERK: STEADY', '+5% ON ALL UNITS'), ('DEF', 'INT RETURNS +10', 'YDS, CAN SCORE')]),
    dict(no='02', tag='TRENCHES', tagc=ORANGE,
         off=('GROUND AND', 'POUND', 'ground', [('QB', 0), ('RB', 10), ('WR', -10), ('OL', 20)]),
         de=('BALL-HAWK', '', 'hawk2', [('SAF', 20), ('LB', -10), ('CB', 0), ('DL', 10)]),
         perks=[('OFF', '1ST RUN EACH', 'DRIVE: +3 YDS'), ('DEF', 'INT RETURNS +10', 'YDS, CAN SCORE')]),
    dict(no='03', tag='TRICKSTER', tagc=GREEN,
         off=('OPTION /', 'SPREAD', 'option', [('QB', -10), ('RB', 20), ('WR', 10), ('OL', 0)]),
         de=('BALANCED', 'DEFENSE', 'bal_def', [('SAF', 5), ('LB', 5), ('CB', 5), ('DL', 5)]),
         perks=[('OFF', 'GOING FOR IT ON', '4TH DOWN: +1 YD'), ('DEF', 'NO PERK: STEADY', '+5% ON ALL UNITS')]),
]
SELECTED = 1
CW, CH, CY = 157, 302, 50
sprites = {}

def meter(x, y, val):
    # 4 slots, each = 5%. green fills for buffs, red fills for nerfs
    n = abs(val) // 5
    for k in range(4):
        sx = x + k * 6
        if k < n: pip(sx, y, GREEN if val > 0 else RED, GREEN_DK if val > 0 else RED_DK)
        else: rect(sx, y, 5, 5, PANEL_LO); px(sx + 2, y + 2, DIM)

def coach_col(x, y, data, side, sel):
    l1, l2, spr, stats = data
    # portrait frame
    rect(x, y, 68, 66, INK)
    rect(x + 1, y + 1, 66, 64, PANEL_LO if not sel else (40, 30, 84))
    # spotlight dither behind the coach
    for j in range(4, 62):
        for i in range(10, 58):
            dx, dy = (i - 34) / 24, (j - 40) / 26
            if dx * dx + dy * dy < 1 and (i + j) % 2 == 0:
                px(x + i, y + j, PANEL if not sel else TEAM_DK)
    s = sprites.setdefault(spr, Image.open(f'{spr}.png'))
    img.paste(s, (x + 10, y + 4), s)
    # role chip
    ry = y + 70
    if side == 'OFF':
        icon(x, ry, SWORD, ORANGE); text(x + 13, ry + 2, 'OFFENSE', ORANGE, shadow=None)
    else:
        icon(x, ry + 1, SHIELD, CYAN); text(x + 13, ry + 2, 'DEFENSE', CYAN, shadow=None)
    text(x, ry + 13, l1, WHITE)
    if l2: text(x, ry + 23, l2, WHITE)
    # stat rows
    sy = y + 106
    for k, (lab, v) in enumerate(stats):
        yy = sy + k * 11
        text(x, yy, lab, MUTED, shadow=None)
        meter(x + 20, yy + 1, v)
    return sy

for idx, p in enumerate(pairs):
    sel = idx == SELECTED
    x = 148 + idx * (CW + 6)
    y = CY - (3 if sel else 0)
    if sel:
        rect(x + 4, y + 5, CW, CH, INK)
        bevel_box(x, y, CW, CH, (44, 38, 92), YELLOW, PANEL_HI, PANEL_LO)
        rect(x + 1, y + 1, CW - 2, 1, WHITE)  # glint
    else:
        drop_shadow(x, y, CW, CH)
        bevel_box(x, y, CW, CH, PANEL, TEAM_DK, PANEL_HI, PANEL_LO)

    # header strip
    rect(x + 3, y + 3, CW - 6, 14, YEL_DK if sel else TEAM_DK)
    text(x + 8, y + 7, f'PAIR {p["no"]}', INK if sel else WHITE, shadow=None if sel else INK)
    tw = text_w(p['tag']) + 8
    tx = x + CW - 6 - tw
    rect(tx, y + 5, tw, 11, INK); rect(tx + 1, y + 6, tw - 2, 9, p['tagc'])
    text(tx + 4, y + 7, p['tag'], INK, shadow=None)

    # two coach columns
    c1x, c2x, cy0 = x + 7, x + 82, y + 21
    coach_col(c1x, cy0, p['off'], 'OFF', sel)
    coach_col(c2x, cy0, p['de'], 'DEF', sel)
    # stat values: draw them in the gap to the right of each meter
    for cx, data in ((c1x, p['off']), (c2x, p['de'])):
        for k, (lab, v) in enumerate(data[3]):
            yy = cy0 + 106 + k * 11
            col = GREEN if v > 0 else RED if v < 0 else DIM
            vs = f'+{v}' if v > 0 else ('0' if v == 0 else str(v))
            text_r(cx + 68, yy, vs, col, shadow=None)
    # (meter is 37px wide starting at +19 → ends at +56; values right-aligned at +68 need ≤2 chars)

    # perks
    py = y + 176
    rect(x + 7, py, CW - 14, 1, PANEL_HI)
    text(x + 8, py + 5, 'PERKS', YELLOW if sel else DIM, shadow=None)
    for k, (side, a, b) in enumerate(p['perks']):
        by = py + 16 + k * 30
        rect(x + 7, by, CW - 14, 26, INK)
        rect(x + 8, by + 1, CW - 16, 24, PANEL_LO)
        if side == 'OFF': icon(x + 11, by + 8, SWORD, ORANGE)
        else: icon(x + 12, by + 9, SHIELD, CYAN)
        text(x + 26, by + 4, a, WHITE, shadow=None)
        text(x + 26, by + 14, b, MUTED if not sel else WHITE, shadow=None)

    # hire button
    by = y + CH - 34
    if sel:
        rect(x + 8, by + 2, CW - 16, 24, YEL_DK)
        rect(x + 8, by, CW - 16, 22, YELLOW)
        rect(x + 8, by, CW - 16, 1, WHITE)
        lbl = 'HIRE PAIR'
        text(x + CW // 2 - text_w(lbl) // 2 + 4, by + 8, lbl, INK, shadow=None)
        icon(x + CW // 2 - text_w(lbl) // 2 - 8, by + 7, '''o.... oo... ooo.. oooo. ooo.. oo... o....''', INK)
    else:
        rect(x + 8, by + 2, CW - 16, 24, INK)
        rect(x + 8, by, CW - 16, 22, PANEL_HI)
        rect(x + 8, by, CW - 16, 1, (90, 86, 150))
        lbl = 'HIRE PAIR'
        text(x + CW // 2 - text_w(lbl) // 2, by + 8, lbl, MUTED, shadow=INK)

    # bouncing cursor arrow above the selected card
    if sel:
        ax = x + CW // 2 - 5
        icon(ax, y - 9, '''ooooooooooo o#########o .o#######o. ..o#####o.. ...o###o... ....o#o.... .....o.....''', YELLOW)

out = img.resize((W * 2, H * 2), Image.NEAREST)
# subtle CRT scanlines
sl = out.load()
for yy in range(1, H * 2, 2):
    for xx in range(W * 2):
        r, g, b = sl[xx, yy]
        sl[xx, yy] = (int(r * .86), int(g * .86), int(b * .86))
out.save('coach_select_8bit_mockup.png')
print('ok')
