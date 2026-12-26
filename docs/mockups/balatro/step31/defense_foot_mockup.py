"""Step 31, third try: a smaller symbol, "INSIDE RUN DEFENSE", and only what a defense beats and
loses to. Also the trigger words. Reference only. Run from the project folder:
SDL_VIDEODRIVER=dummy .venv/bin/python docs/mockups/balatro/step31/defense_foot_mockup.py
"""
from matchup_final_mockup import (BG, COLOR, DARK, F, GOLD, GRAY, GREEN, H, INK, ORDER, OUT, P, RED, TITLE, W,
                                  WHITE, icon, level, player, shield, text)
import pygame

OK, BAD = (24, 122, 58), (150, 40, 38)


def mark(s, good, center, size=9):
    x, y = center
    if good:
        pygame.draw.lines(s, WHITE, False, [(x - size, y), (x - size // 3, y + size * .7), (x + size, y - size * .7)], 5)
    else:
        pygame.draw.line(s, WHITE, (x - size * .7, y - size * .7), (x + size * .7, y + size * .7), 5)
        pygame.draw.line(s, WHITE, (x - size * .7, y + size * .7), (x + size * .7, y - size * .7), 5)


def foot(s, family, area, style):
    beats = [family]
    loses = [p for p in ORDER if level(family, p) == 0]
    left = pygame.Rect(area.x + 3, area.y, round(area.w * .4) - 4, area.h)
    right = pygame.Rect(left.right + 4, area.y, area.right - left.right - 7, area.h)
    if style == "rows":
        rows = [pygame.Rect(area.x + 3, area.y + i * (area.h // 2 + 1), area.w - 6, area.h // 2 - 2) for i in (0, 1)]
        for row, words, plays, color in zip(rows, ("BEATS", "LOSES TO"), (beats, loses), (OK, BAD)):
            pygame.draw.rect(s, color, row, border_radius=6)
            text(s, words, (row.x + 8, row.centery), 18, WHITE, "midleft")
            for i, play in enumerate(plays):
                icon(s, play, (row.right - 20 - i * 34, row.centery), 28, WHITE, color, outline=False)
        return
    for box, words, plays, good in ((left, "BEATS", beats, True), (right, "LOSES TO", loses, False)):
        color = OK if good else BAD
        pygame.draw.rect(s, color, box, border_radius=6)
        y = box.y + 13
        if style == "words":
            text(s, words, (box.centerx, y), 18, WHITE, "center")
        else:
            mark(s, good, (box.centerx, y))
        for i, play in enumerate(plays):
            x = box.centerx + (i - (len(plays) - 1) / 2) * 46
            icon(s, play, (x, box.bottom - 24), 38, WHITE, color, outline=False)


def card(family, defense, head, style="words"):
    s = pygame.Surface((W * 2, H * 2), pygame.SRCALPHA)
    pygame.draw.rect(s, (216, 222, 226), s.get_rect(), border_radius=14)
    inner = s.get_rect().inflate(-12, -12)
    pygame.draw.rect(s, (22, 26, 29), inner, border_radius=9)
    band = pygame.Rect(inner.x, inner.y, inner.w, 72)
    pygame.draw.rect(s, COLOR[family], band, border_top_left_radius=9, border_top_right_radius=9)
    first, second = TITLE[family]
    lines = (f"{first} {second}", "DEFENSE") if defense else (first, second)
    for i, words in enumerate(lines):
        size = 27 if len(words) < 12 else 30
        text(s, words, (band.centerx, band.y + 20 + i * 32), size, WHITE, "center")
    scene = pygame.Rect(inner.x, band.bottom, inner.w, 218)
    pygame.draw.rect(s, DARK[family], scene)
    center = (scene.x + 40, scene.y + 44)
    if defense:
        shield(s, center, 66, WHITE)
        icon(s, family, (center[0], center[1] - 2), 44, COLOR[family], WHITE, outline=False)
    else:
        icon(s, family, center, 66, WHITE, COLOR[family])
    player(s, P.LINEBACKERS if defense else P.RB, head, pygame.Rect(scene.x + 44, scene.y + 30, scene.w - 50, 184))
    tag = pygame.Rect(scene.right - 56, scene.y, 56, 38)
    pygame.draw.rect(s, GOLD, tag)
    text(s, "LB" if defense else "RB", tag.center, 27, INK, "center")
    for i in range(4):
        pygame.draw.rect(s, GREEN, (inner.x + 4 + i * 54, scene.bottom + 5, 50, 12))
    area = pygame.Rect(inner.x, scene.bottom + 22, inner.w, inner.bottom - scene.bottom - 27)
    if defense:
        foot(s, family, area, style)
    else:
        text(s, "22S", (inner.right - 8, inner.bottom - 6), 18, WHITE, "bottomright")
    return s


def row(name, title, line, cards):
    s = pygame.Surface((24 + len(cards) * 252, 600))
    s.fill(BG)
    text(s, title, (24, 18), 27, GOLD)
    text(s, line, (24, 54), 18, WHITE)
    for i, (label, args) in enumerate(cards):
        text(s, label, (24 + i * 252 + W, 100), 18, GRAY, "midtop")
        s.blit(card(*args), (24 + i * 252, 126))
    pygame.image.save(s, OUT / name)


row("foot-choices.png", "WHAT IT BEATS, WHAT BEATS IT", "Three ways to show it on the same card.",
    (("A: WORDS", (F.INSIDE_RUN, True, 10, "words")), ("B: CHECK AND X", (F.INSIDE_RUN, True, 10, "marks")),
     ("C: TWO ROWS", (F.INSIDE_RUN, True, 10, "rows")), ("THE PLAY IT BEATS", (F.INSIDE_RUN, False, 0))))
row("foot-all-defenses.png", "THE FOUR DEFENSES", "Smaller symbols, so the player is easy to see.",
    tuple(("YOUR DEFENSE", (f, True, 10 + i, "marks")) for i, f in enumerate(ORDER)))
s = pygame.Surface((3 * 8 * 126 // 3 + 30, 240))
s.fill(BG)
for i in range(8):
    small = card(ORDER[i % 4], i >= 4, i % 4 + (10 if i >= 4 else 0), "marks")
    s.blit(pygame.transform.smoothscale(small, (W, H)), (20 + i * 126, 17))
pygame.image.save(s, OUT / "foot-real-size.png")

# The trigger words, on coach-style tiles.
s = pygame.Surface((1210, 330))
s.fill(BG)
text(s, "ONE TRIGGER WORD, THEN WHAT HAPPENS", (24, 18), 27, GOLD)
tiles = (("RUN HEAVY", "RUN", "+2 YARDS"), ("CLUTCH", "4TH DOWN", "+6 YARDS"), ("SPARK PLUG", "FIRST DOWN", "DRAW 1 CARD"),
         ("SAME PLAY", "REPEAT", "+4 YARDS"), ("CLOSER", "AHEAD", "RIVAL PLAYS -3 YARDS"),
         ("PICKPOCKET", "3RD-DOWN STOP", "RIVAL DISCARDS 1 CARD"), ("BIG HAND", "START OF DRIVE", "HOLD 4 CARDS, NOT 3"),
         ("BOUNTY HUNTER", "TAKEAWAY", "+3 AP AFTER THE GAME"))
for i, (name, word, effect) in enumerate(tiles):
    box = pygame.Rect(24 + i % 4 * 292, 66 + i // 4 * 128, 280, 114)
    pygame.draw.rect(s, (22, 26, 29), box, border_radius=10)
    pygame.draw.rect(s, (110, 120, 128), box, 2, border_radius=10)
    text(s, name, (box.x + 14, box.y + 12), 18, GRAY)
    chip = text(s, word, (box.x + 22, box.y + 42), 18, GOLD).inflate(16, 10)
    pygame.draw.rect(s, GOLD, chip, border_radius=5)
    text(s, word, (box.x + 22, box.y + 42), 18, INK)
    text(s, effect, (box.x + 14, box.y + 78), 18, WHITE)
pygame.image.save(s, OUT / "trigger-words.png")
