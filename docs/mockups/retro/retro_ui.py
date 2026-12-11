"""Shared retro UI kit: palette, 5x7 font, icons, frames. Used by every screen."""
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
glyph('&', '.##.. #..#. #.#.. .#... #.#.# #..#. .##.#')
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
def icon(x, y, rows, main, dark=INK, light=WHITE, scale=1):
    for j, row in enumerate(rows.split()):
        for i, b in enumerate(row):
            c = {'#': main, 'o': dark, 'w': light}.get(b)
            if c: rect(x + i * scale, y + j * scale, scale, scale, c)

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


def pip(x, y, c, dk): rect(x, y, 5, 5, dk); rect(x, y, 4, 4, c)

def wrap(s, n):
    out, line = [], ''
    for w in s.split():
        if len(line) + len(w) + (1 if line else 0) > n: out.append(line); line = w
        else: line = (line + ' ' + w) if line else w
    if line: out.append(line)
    return out

def background(skip=None):
    for y in range(H):
        for x in range(W):
            c = BG0 if y < 180 else BG1
            if 150 < y < 210 and (x + y) % 2 == 0: c = BG1
            img.putpixel((x, y), c)
    for yl in range(44, H, 32):
        for x in range(0, W, 4): rect(x, yl, 2, 1, (32, 30, 66))
    for (sx, sy) in [(300, 8), (360, 22), (420, 6), (470, 30), (250, 26), (520, 14), (600, 40), (230, 6)]:
        if skip and skip[0] <= sx <= skip[2] and skip[1] <= sy <= skip[3]: continue
        px(sx, sy, MUTED); px(sx + 1, sy, DIM); px(sx - 1, sy, DIM); px(sx, sy - 1, DIM); px(sx, sy + 1, DIM)

def title(main, accent=None, sub=''):
    text(10, 8, main, YELLOW, scale=2)
    w = text_w(main, 2)
    if accent:
        text(10 + w + 12, 8, accent, TEAM_LT, scale=2); w += 12 + text_w(accent, 2)
    rect(10, 26, w, 2, YEL_DK)
    rect(10, 32, 7, 7, INK); rect(11, 33, 5, 5, TEAM); px(12, 34, TEAM_LT)
    text(21, 32, 'MOLLY', TEAM_LT)
    text(21 + text_w('MOLLY') + 6, 32, sub, MUTED)

def run_map(mx=360, current=0, label='RUN 01'):
    text(mx, 5, label, MUTED)
    nodes = ['DRAFT', 'WK1', 'WK2', 'WK3', 'BOWL']
    for i, n in enumerate(nodes):
        cx = mx + i * 40
        if i < len(nodes) - 1:
            for k in range(cx + 9, cx + 40, 3): px(k, 21, DIM)
        if i == current:
            rect(cx, 16, 11, 11, INK); rect(cx + 1, 17, 9, 9, YELLOW); rect(cx + 3, 19, 5, 5, WHITE)
        elif i == len(nodes) - 1:
            rect(cx, 16, 11, 11, INK); rect(cx + 1, 17, 9, 9, RED_DK); icon(cx + 1, 18, BALL, ORANGE)
        else:
            rect(cx + 1, 17, 9, 9, INK); rect(cx + 2, 18, 7, 7, PANEL_HI)
        text(cx + 5 - text_w(n) // 2, 29, n, YELLOW if i == current else DIM, shadow=None)

def pause_key():
    bx = 570
    bevel_box(bx, 8, 62, 18, PANEL, PANEL_HI, PANEL_HI, PANEL_LO)
    text(bx + 7, 13, 'ESC', YELLOW); text(bx + 29, 13, 'PAUSE', WHITE)

def side_panel(label, LX=8, LY=50, LW=132, LH=302):
    drop_shadow(LX, LY, LW, LH)
    bevel_box(LX, LY, LW, LH, PANEL, TEAM_DK, PANEL_HI, PANEL_LO)
    rect(LX + 3, LY + 3, LW - 6, 14, TEAM_DK)
    text(LX + 8, LY + 7, label, WHITE)

def card_frame(x, y, w, h, sel):
    if sel:
        rect(x + 4, y + 5, w, h, INK)
        bevel_box(x, y, w, h, (44, 38, 92), YELLOW, PANEL_HI, PANEL_LO)
        rect(x + 1, y + 1, w - 2, 1, WHITE)
    else:
        drop_shadow(x, y, w, h)
        bevel_box(x, y, w, h, PANEL, TEAM_DK, PANEL_HI, PANEL_LO)

CURSOR = '''ooooooooooo o#########o .o#######o. ..o#####o.. ...o###o... ....o#o.... .....o.....'''
PLAY = '''o.... oo... ooo.. oooo. ooo.. oo... o....'''

def button(x, y, w, label, sel):
    if sel:
        rect(x, y + 2, w, 24, YEL_DK); rect(x, y, w, 22, YELLOW); rect(x, y, w, 1, WHITE)
        tx = x + w // 2 - text_w(label) // 2 + 4
        icon(tx - 12, y + 7, PLAY, INK); text(tx, y + 8, label, INK, shadow=None)
    else:
        rect(x, y + 2, w, 24, INK); rect(x, y, w, 22, PANEL_HI); rect(x, y, w, 1, (90, 86, 150))
        text(x + w // 2 - text_w(label) // 2, y + 8, label, MUTED)

def spotlight(x, y, w, h, c):
    cx, cy = w / 2, h * .6
    for j in range(2, h - 2):
        for i in range(2, w - 2):
            dx, dy = (i - cx) / (w * .36), (j - cy) / (h * .4)
            if dx * dx + dy * dy < 1 and (i + j) % 2 == 0: px(x + i, y + j, c)

def sprite(name, x, y):
    s = Image.open(f'{name}.png'); img.paste(s, (x, y), s); return s

def save(path):
    out = img.resize((W * 2, H * 2), Image.NEAREST)
    sl = out.load()
    for yy in range(1, H * 2, 2):
        for xx in range(W * 2):
            r, g, b = sl[xx, yy]; sl[xx, yy] = (int(r * .86), int(g * .86), int(b * .86))
    out.save(path)
