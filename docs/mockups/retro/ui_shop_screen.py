"""Retro 8-bit 'Shop' mockup — shares retro_ui with the coach select + draft screens."""
from retro_ui import *

FIST = '''.oooo... o#w##oo. o####w#o o######o o#####o. .o###o.. .oooo...'''
FLAME = '''...o.... ..o#o... .o##o.o. o##w#o#o o#www##o o##w##o. .oooooo.'''
COIN = '''..oooo.. .o#ww#o. o#w##w#o o#w##w#o o#w##w#o o##ww##o .o####o. ..oooo..'''
HOURGLASS = '''ooooooo .o###o. ..o#o.. ...o... ..o.o.. .o###o. ooooooo'''
UP = '''...o... ..o#o.. .o###o. o##w##o ..o#o.. ..o#o.. ..ooo..'''
LOCK_BIG = '''...oooo... ..o####o.. .o#o..o#o. .o#o..o#o. oooooooooo o#ww#####o o#w#oo###o o###oo###o o####o###o o########o oooooooooo'''
GRID = '''##.##.##.## ##.##.##.## ........... ##.##.##.## ##.##.##.##'''

def img_paste(name, x, y):
    s = Image.open(f'{name}.png'); img.paste(s, (x, y), s); return s

def dashed(x, y, w, h, c=DIM):
    rect(x, y, w, h, PANEL_LO)
    for i in range(x, x + w, 4):
        rect(i, y, 2, 1, c); rect(i, y + h - 1, 2, 1, c)
    for j in range(y, y + h, 4):
        rect(x, j, 1, 2, c); rect(x + w - 1, j, 1, 2, c)

def price(x, y, w, cost, state='buy'):
    """state: buy (affordable), unlock (affordable unlock), off (can't yet)"""
    label = f'{cost} AP'
    if state == 'buy':
        rect(x, y + 2, w, 14, YEL_DK); rect(x, y, w, 13, YELLOW); rect(x, y, w, 1, WHITE)
        ink, ic, icc = INK, COIN, YEL_DK
    elif state == 'unlock':
        rect(x, y, w, 15, INK); rect(x + 1, y + 1, w - 2, 13, YELLOW); rect(x + 2, y + 2, w - 4, 11, PANEL)
        ink, ic, icc = YELLOW, None, None
    else:
        rect(x, y, w, 15, INK); rect(x + 1, y + 1, w - 2, 13, PANEL)
        ink, ic, icc = DIM, None, None
    tw = text_w(label) + 10
    tx = x + w // 2 - tw // 2
    if ic: icon(tx, y + 2, ic, YELLOW, INK, WHITE)
    else: icon(tx, y + 3, LOCK, ink if state == 'unlock' else DIM)
    text(tx + 11, y + 3, label, ink, shadow=None)

def panel(x, y, w, h, label):
    drop_shadow(x, y, w, h)
    bevel_box(x, y, w, h, PANEL, TEAM_DK, PANEL_HI, PANEL_LO)
    rect(x + 3, y + 3, w - 6, 14, TEAM_DK)
    text(x + 8, y + 7, label, WHITE)

def locked_slot(x, y, w, h, name, note, cost, state):
    dashed(x, y, w, h)
    cx = x + w // 2
    icon(cx - 10, y + h // 2 - 32, LOCK_BIG, MUTED, INK, WHITE, scale=2)
    text(cx - text_w(name) // 2, y + h // 2 - 6, name, MUTED, shadow=None)
    if note:
        for k, ln in enumerate(wrap(note, (w - 8) // 6)):
            text(cx - text_w(ln) // 2, y + h // 2 + 4 + k * 9, ln, DIM, shadow=None)
    price(x + 5, y + h - 21, w - 10, cost, state)

# ============================================================================
background(skip=(0, 0, 640, 40))
title('SHOP', None, '* WEEK 1 * DAY 1')
run_map(mx=212, current=1)

# opponent banner
ox, oy, ow = 404, 6, 152
bevel_box(ox, oy, ow, 32, PANEL, RED_DK, PANEL_HI, PANEL_LO)
rect(ox + 5, oy + 5, 30, 22, INK); rect(ox + 6, oy + 6, 28, 20, PANEL_LO)
img_paste('opp_helmet', ox + 7, oy + 6)
text(ox + 41, oy + 6, 'NEXT UP * WEEK 01', DIM, shadow=None)
text(ox + 41, oy + 16, 'VS YETIS', WHITE)
# rivalry / scouting bar
for k in range(17):
    rect(ox + 41 + k * 6, oy + 26, 5, 2, TEAM_LT if k < 11 else CYAN)

# AP wallet
ax, aw = 562, 70
rect(ax + 3, 9, aw, 30, INK)
bevel_box(ax, 6, aw, 30, (44, 38, 92), YELLOW, PANEL_HI, PANEL_LO)
icon(ax + 7, 15, COIN, YELLOW, INK, WHITE)
icon(ax + 9, 17, '''.... ....''', YELLOW)
text(ax + 20, 13, '12', YELLOW, scale=2)
text(ax + 48, 18, 'AP', WHITE)

# ---- roster strip ------------------------------------------------------------
RY, RH = 44, 34
# depth chart button
bevel_box(8, RY, 54, RH, PANEL, PANEL_HI, PANEL_HI, PANEL_LO)
icon(22, RY + 6, GRID, MUTED)
text(35 - text_w('DEPTH') // 2, RY + 14, 'DEPTH', WHITE, shadow=None)
text(35 - text_w('CHART') // 2, RY + 23, 'CHART', WHITE, shadow=None)

roster = [('QB', '55.7'), ('RB', '53.6'), ('WR', '57.8'), ('OL', '56.7'),
          ('DL', '59.4'), ('LB', '46.8'), ('CB', '49'), ('S', '62.4')]
tx0, tw_ = 67, 68
for k, (pos, pw) in enumerate(roster):
    x = tx0 + k * (tw_ + 2) + (4 if k >= 4 else 0)   # small gap between offense / defense
    side_col = ORANGE if k < 4 else CYAN
    rect(x, RY, tw_, RH, INK)
    rect(x + 1, RY + 1, tw_ - 2, RH - 2, PANEL_LO)
    rect(x + 1, RY + 1, tw_ - 2, 1, PANEL_HI)
    rect(x + 1, RY + RH - 3, tw_ - 2, 2, side_col)
    s = Image.open(f'head_{pos}.png')
    img.paste(s, (x + 3, RY + RH - 3 - s.height), s)
    text_r(x + tw_ - 4, RY + 4, pos, side_col, shadow=None)
    text_r(x + tw_ - 4, RY + 14, pw, WHITE)
    icon(x + tw_ - 37, RY + 23, FIST, ORANGE)
    text_r(x + tw_ - 4, RY + 23, 'PWR', DIM, shadow=None)

# ---- player upgrades -----------------------------------------------------------
PX, PY, PW, PH = 8, 84, 302, 112
panel(PX, PY, PW, PH, 'PLAYER UPGRADES')
ups = [('up_rb', 'RB', FIST, ORANGE, '+2', 2, 'timer'),
       ('up_dl', 'D-LINE', FLAME, RED, '-2%', 2, 'timer'),
       ('up_wr', 'WR', FIST, ORANGE, '+1', 3, 'up')]
SEL_UP = 0
sw = 68
for k, (spr, pos, ic, icc, val, cost, badge) in enumerate(ups):
    x = PX + 7 + k * (sw + 4)
    y = PY + 21
    sel = k == SEL_UP
    h = 85
    if sel:
        rect(x - 1, y - 1, sw + 2, h + 2, INK); rect(x, y, sw, h, YELLOW); rect(x + 1, y + 1, sw - 2, h - 2, (44, 38, 92))
    else:
        rect(x, y, sw, h, INK); rect(x + 1, y + 1, sw - 2, h - 2, PANEL_LO)
    # portrait
    rect(x + 4, y + 4, sw - 8, 34, INK)
    rect(x + 5, y + 5, sw - 10, 32, TEAM_DK if sel else PANEL)
    spotlight(x + 4, y + 4, sw - 8, 34, (40, 30, 84) if sel else PANEL_LO)
    s = Image.open(f'{spr}.png')
    img.paste(s, (x + sw // 2 - s.width // 2, y + 6), s)
    rect(x + 5, y + 35, sw - 10, 2, TEAM)
    if badge == 'timer': icon(x + sw - 13, y + 7, HOURGLASS, YELLOW)
    else:
        rect(x + sw - 15, y + 6, 9, 9, INK); icon(x + sw - 14, y + 7, UP, CYAN, INK, WHITE)
    text(x + sw // 2 - text_w(pos) // 2, y + 42, pos, WHITE)
    # effect row
    rect(x + 4, y + 52, sw - 8, 12, INK)
    ew = text_w(val) + 12
    icon(x + sw // 2 - ew // 2, y + 54, ic, icc)
    text(x + sw // 2 - ew // 2 + 11, y + 55, val, GREEN if val.startswith('+') or icc == RED else WHITE, shadow=None)
    price(x + 4, y + 67, sw - 8, cost, 'buy')
locked_slot(PX + 7 + 3 * (sw + 4), PY + 21, sw, 85, 'SLOT 4', '', 4, 'unlock')

# ---- coach upgrades ---------------------------------------------------------------
CX, CY_, CW_, CH_ = 8, 202, 302, 116
panel(CX, CY_, CW_, CH_, 'COACH UPGRADES')
locked_slot(CX + 7, CY_ + 21, 141, 88, 'SLOT 1', 'AFTER WEEK 3', 4, 'off')
locked_slot(CX + 154, CY_ + 21, 141, 88, 'SLOT 2', 'UNLOCK SLOT 1 FIRST', 6, 'off')

# ---- plays & schemes -------------------------------------------------------------
SX, SY, SW, SH = 316, 84, 316, 234
panel(SX, SY, SW, SH, 'PLAYS & SCHEMES')
plays = [
    ('DEFENSE CALL', 'COVER TWO SHELL', ('S', 'CB'), ('stop', 'DEEP PASS'), 2),
    ('DEFENSE CALL', 'PRESS MAN', ('DL', 'CB'), ('stop', 'SCREEN PASS'), 2),
    ('DEFENSE CALL', 'SINKING ZONE', ('S', 'LB'), ('stop', 'PLAY-ACTION PASS'), 2),
    ('PASS', 'RUNNING BACK SCREEN', ('RB', 'WR'), ('pass', ('6.3', 'EST YDS'), ('22S', 'CLOCK')), 2),
]
pw_, ph_ = 98, 103
def play_card(x, y, kind, name, chips, info, cost):
    col = CYAN if kind == 'DEFENSE CALL' else ORANGE
    dk = (30, 96, 120) if kind == 'DEFENSE CALL' else (140, 70, 24)
    rect(x + 3, y + 3, pw_, ph_, INK)
    rect(x, y, pw_, ph_, INK); rect(x + 1, y + 1, pw_ - 2, ph_ - 2, PANEL_LO)
    # type strip
    rect(x + 1, y + 1, pw_ - 2, 11, col); rect(x + 1, y + 11, pw_ - 2, 1, dk)
    icon(x + 4, y + 2, SHIELD if kind == 'DEFENSE CALL' else SWORD, INK, INK, WHITE)
    text(x + 16, y + 3, kind, INK, shadow=None)
    # name (1-2 lines, centered)
    lines = wrap(name, 15)
    ny = y + 22 - (len(lines) - 1) * 5
    for k, ln in enumerate(lines):
        text(x + pw_ // 2 - text_w(ln) // 2, ny + k * 10, ln, WHITE)
    # position chips side by side
    cw2 = (pw_ - 12) // 2
    for k, c in enumerate(chips):
        cx = x + 4 + k * (cw2 + 4)
        rect(cx, y + 39, cw2, 13, INK); rect(cx + 1, y + 40, cw2 - 2, 11, PANEL)
        text(cx + cw2 // 2 - text_w(c) // 2, y + 42, c, TEAM_LT, shadow=None)
    # info box
    by = y + 55
    rect(x + 4, by, pw_ - 8, 24, INK); rect(x + 5, by + 1, pw_ - 10, 22, BG0)
    if info[0] == 'stop':
        icon(x + 8, by + 8, SHIELD, CYAN)
        ls = wrap(info[1], 12)
        text(x + 20, by + 2, 'STOPS', DIM, shadow=None) if len(ls) == 1 else None
        yy = by + 12 if len(ls) == 1 else by + 4
        for k, ln in enumerate(ls):
            text(x + 20, yy + k * 9, ln, CYAN, shadow=None)
    else:
        for k, (v, lab) in enumerate(info[1:]):
            cx = x + 5 + k * ((pw_ - 10) // 2)
            mid = cx + (pw_ - 10) // 4
            text(mid - text_w(v) // 2, by + 3, v, WHITE)
            text(mid - text_w(lab) // 2, by + 13, lab, DIM, shadow=None)
        rect(x + pw_ // 2, by + 4, 1, 16, PANEL_HI)
    price(x + 4, y + ph_ - 20, pw_ - 8, cost, 'buy')

for k, p in enumerate(plays):
    r, c = divmod(k, 3)
    play_card(SX + 7 + c * (pw_ + 4), SY + 21 + r * (ph_ + 5), *p)
locked_slot(SX + 7 + 1 * (pw_ + 4), SY + 21 + ph_ + 5, pw_, ph_, 'SLOT 5', '', 4, 'unlock')
locked_slot(SX + 7 + 2 * (pw_ + 4), SY + 21 + ph_ + 5, pw_, ph_, 'SLOT 6', 'UNLOCK SLOT 5 FIRST', 5, 'off')

# ---- bottom action bar -----------------------------------------------------------
BY = 326
def bar_btn(x, w, label, kind='plain'):
    if kind == 'go':
        rect(x, BY + 3, w, 24, YEL_DK); rect(x, BY, w, 22, YELLOW); rect(x, BY, w, 1, WHITE)
        tx = x + w // 2 - text_w(label) // 2 + 5
        icon(tx - 12, BY + 7, PLAY, INK); text(tx, BY + 8, label, INK, shadow=None)
    else:
        rect(x + 3, BY + 3, w, 22, INK)
        bevel_box(x, BY, w, 22, PANEL, PANEL_HI, PANEL_HI, PANEL_LO)
        text(x + w // 2 - text_w(label) // 2, BY + 8, label, WHITE)

rect(11, BY + 3, 98, 22, INK)
bevel_box(8, BY, 98, 22, PANEL, PANEL_HI, PANEL_HI, PANEL_LO)
text(16, BY + 8, 'NEXT DAY', WHITE)
icon(70, BY + 7, COIN, YELLOW, INK, WHITE)
text(81, BY + 8, '1 AP', YELLOW, shadow=None)
bar_btn(110, 72, 'PLAYBOOK')
hint = 'UNSPENT AP EXPIRES AT KICKOFF'
icon(190, BY + 7, HOURGLASS, ORANGE)
text(200, BY + 8, hint, ORANGE, shadow=None)
bar_btn(380, 182, 'FINISH SHOP / START MATCH', 'go')
bar_btn(568, 64, 'ESC PAUSE')
save('shop_8bit_mockup.png')
print('ok')
