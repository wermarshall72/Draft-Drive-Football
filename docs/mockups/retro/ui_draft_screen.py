"""Retro 8-bit 'Draft Pool' mockup — shares retro_ui with the coach select screen."""
from retro_ui import *

FIST = '''.oooo... o#w##oo. o####w#o o######o o#####o. .o###o.. .oooo...'''
FLAME = '''...o.... ..o#o... .o##o.o. o##w#o#o o#www##o o##w##o. .oooooo.'''
HEART = '''.oo.oo.. o#wo##o. o#####o. o#####o. .o###o.. ..o#o... ...o....'''
LINK = '''.ooo..... o#.#o.... o#.#ooo.. .o##..#o. ..ooo.#o. .....o#o. ......o..'''

background()
title('DRAFT POOL', 'QB', '* PICK 1 OF 8')
run_map(current=0)
pause_key()

# pick progress: 8 slots under the run map
text(360, 41, 'PICKS', DIM, shadow=None)
for k in range(8):
    x = 396 + k * 12
    rect(x, 40, 9, 9, INK)
    rect(x + 1, 41, 7, 7, YELLOW if k == 0 else PANEL_LO)
    if k == 0: px(x + 2, 42, WHITE)

# ---- left: roster ----------------------------------------------------------------
LX, LY, LW = 8, 50, 132
side_panel('BUILD YOUR ROSTER')
text(LX + 8, LY + 23, 'STAFF', DIM, shadow=None)
text(LX + 44, LY + 23, 'BAL.OFF', ORANGE, shadow=None)
text(LX + 44, LY + 32, 'BALL-HAWK', CYAN, shadow=None)

roster = [('QB', 5), ('RB', 5), ('WR', 5), ('O-LINE', 5), ('D-LINE', 10),
          ('LINEBACKERS', -10), ('CORNERBACKS', 0), ('SAFETIES', 20)]
CUR, PARTNER = 0, 3
for k, (pos, v) in enumerate(roster):
    y = LY + 44 + k * 31
    x = LX + 7
    w = LW - 14
    if k == CUR:
        rect(x, y, w, 28, INK); rect(x + 1, y + 1, w - 2, 26, YELLOW); rect(x + 2, y + 2, w - 4, 24, (44, 38, 92))
        icon(x - 5, y + 10, '''o... oo.. ooo. oo.. o...''', YELLOW)
    else:
        rect(x, y, w, 28, INK); rect(x + 1, y + 1, w - 2, 26, PANEL_LO)
        if k == PARTNER: rect(x + 1, y + 1, 2, 26, CYAN)
    text(x + 6, y + 5, pos, WHITE if k == CUR else MUTED)
    if k == CUR:
        text(x + 6, y + 16, 'PICKING NOW', YELLOW, shadow=None)
    elif k == PARTNER:
        icon(x + 6, y + 15, LINK, CYAN); text(x + 17, y + 16, 'PARTNER', CYAN, shadow=None)
    else:
        text(x + 6, y + 16, 'UP NEXT', DIM, shadow=None)
    # coach bonus as pips (same language as the coach screen)
    n = abs(v) // 5
    for p in range(4):
        sx = x + w - 30 + p * 6
        if p < n: pip(sx, y + 6, GREEN if v > 0 else RED, GREEN_DK if v > 0 else RED_DK)
        else: rect(sx, y + 6, 5, 5, PANEL); px(sx + 2, y + 8, DIM)
    vs = f'+{v}%' if v > 0 else f'{v}%'
    text_r(x + w - 6, y + 16, vs, GREEN if v > 0 else RED if v < 0 else DIM, shadow=None)

# ---- draft cards ------------------------------------------------------------------
cards = [
    dict(name='POCKET ANCHOR', spr='qb_anchor', base='53', boost='55.65', vol=6, sta=52, partner='O-LINE',
         ab='POCKET PRESENCE', tags=[('1/DRIVE', MUTED)],
         rule='SNAP 5+ OF A DRIVE: QB +5 POWER.',
         detail='NOT ON 2-PT TRIES. LASTS THE REST OF THE DRIVE.'),
    dict(name='MESH READER', spr='qb_mesh', base='50', boost='52.5', vol=8, sta=59, partner='RB',
         ab='MESH READ', tags=[('W/ RB', GREEN), ('1/DRIVE', MUTED)],
         rule='TOSS RUN 4+ YDS: DRAW A PLAY-ACTION CARD.',
         detail='NO TURNOVER. DRAW PILE, ELSE DISCARD.'),
    dict(name='SILENT-COUNT CALLER', spr='qb_silent', base='53', boost='55.65', vol=6, sta=51, partner='O-LINE',
         ab='SILENT COUNT', tags=[('1/HALF', MUTED)],
         rule='STOPPED ON 3RD/4TH? IGNORE IT.',
         detail='NO POWER, YARDS OR RISK LOST. STOP PERKS STILL APPLY.'),
]
SEL = 0
CW, CH, CY = 157, 302, 50

for idx, c in enumerate(cards):
    sel = idx == SEL
    x = 148 + idx * (CW + 6)
    y = CY - (3 if sel else 0)
    card_frame(x, y, CW, CH, sel)

    # header strip: name + position badge
    rect(x + 3, y + 3, CW - 6, 14, YEL_DK if sel else TEAM_DK)
    text(x + 8, y + 7, c['name'], INK if sel else WHITE, shadow=None if sel else INK)
    bx = x + CW - 24
    rect(bx, y + 5, 18, 11, INK); rect(bx + 1, y + 6, 16, 9, TEAM_LT)
    text(bx + 4, y + 7, 'QB', INK, shadow=None)

    # portrait
    px0, py0, pw, ph = x + 7, y + 21, CW - 14, 66
    rect(px0, py0, pw, ph, INK)
    rect(px0 + 1, py0 + 1, pw - 2, ph - 2, (40, 30, 84) if sel else PANEL_LO)
    spotlight(px0, py0, pw, ph, TEAM_DK if sel else PANEL)
    s = Image.open(f"{c['spr']}.png")
    img.paste(s, (px0 + pw // 2 - s.width // 2, py0 + 3), s)
    rect(px0 + 1, py0 + ph - 3, pw - 2, 2, TEAM)  # team-color base bar

    # stat sheet
    sy = y + 92
    rect(x + 7, sy, CW - 14, 50, INK); rect(x + 8, sy + 1, CW - 16, 48, PANEL_LO)
    icon(x + 11, sy + 4, FIST, ORANGE)
    text(x + 22, sy + 5, 'POWER', ORANGE, shadow=None)
    bw = text_w(c['boost'])
    text_r(x + CW - 11, sy + 5, c['boost'], GREEN, shadow=None)
    icon(x + CW - 11 - bw - 9, sy + 5, PLAY, MUTED)
    text_r(x + CW - 11 - bw - 11, sy + 5, c['base'], WHITE, shadow=None)
    # coach chip
    chip = '+5% COACH'
    cw_ = text_w(chip) + 6
    rect(x + CW - 11 - cw_, sy + 14, cw_, 9, GREEN_DK)
    text(x + CW - 8 - cw_, sy + 15, chip, WHITE, shadow=None)
    # volatility
    icon(x + 11, sy + 25, FLAME, RED)
    text(x + 22, sy + 26, 'RISK', RED, shadow=None)
    for p in range(10):
        bx2 = x + 52 + p * 6
        rect(bx2, sy + 27, 5, 5, RED if p < c['vol'] // 2 else PANEL)
    text_r(x + CW - 11, sy + 26, f"{c['vol']}%", WHITE, shadow=None)
    # stamina
    icon(x + 11, sy + 37, HEART, GREEN)
    text(x + 22, sy + 38, 'STAM', GREEN, shadow=None)
    for p in range(10):
        bx2 = x + 52 + p * 6
        rect(bx2, sy + 39, 5, 5, GREEN if p < round(c['sta'] / 10) else PANEL)
    text_r(x + CW - 11, sy + 38, f"{c['sta']}%", WHITE, shadow=None)

    # partner synergy
    ky = y + 147
    icon(x + 8, ky, LINK, CYAN)
    text(x + 20, ky + 1, 'PARTNER', CYAN, shadow=None)
    text(x + 20 + text_w('PARTNER') + 6, ky + 1, c['partner'], WHITE)
    text(x + 8, ky + 12, '+10% WHEN BOTH PLAY', MUTED, shadow=None)
    text(x + 8, ky + 22, f"{c['partner']} PICK TO COME", DIM, shadow=None)

    # ability box
    ay = y + 182
    ah = 80
    rect(x + 7, ay, CW - 14, ah, INK)
    rect(x + 8, ay + 1, CW - 16, ah - 2, PANEL_LO)
    icon(x + 11, ay + 4, STAR, YELLOW)
    text(x + 23, ay + 5, c['ab'], YELLOW)
    tx = x + CW - 10
    for t, tc in reversed(c['tags']):
        tw = text_w(t) + 6
        tx -= tw
        rect(tx, ay + 16, tw, 9, INK); rect(tx + 1, ay + 17, tw - 2, 7, PANEL)
        text(tx + 3, ay + 17, t, tc, shadow=None)
        tx -= 3
    ly = ay + 29
    for ln in wrap(c['rule'], 22):
        text(x + 11, ly, ln, WHITE); ly += 10
    ly += 2
    for ln in wrap(c['detail'], 22):
        text(x + 11, ly, ln, MUTED, shadow=None); ly += 9

    button(x + 8, y + CH - 34, CW - 16, 'DRAFT QB', sel)

    if sel:
        icon(x + CW // 2 - 5, y - 9, CURSOR, YELLOW)

save('draft_pool_8bit_mockup.png')
print('ok')
