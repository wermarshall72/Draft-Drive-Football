"""Draws the two staff-screen choices for plan step 26. Reference only.

SDL_VIDEODRIVER=dummy .venv/bin/python docs/mockups/balatro/staff_mockup.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
import pygame

pygame.display.init()
pygame.font.init()
from src.ui import pixel
from src.ui.coach_art import draw_coach_portrait
from src.ui.football_ui_kit import plain_font
from src.ui.pixel import turf_field
from src.ui.surfaces import opaque_surface

R = pygame.Rect
OUT = ROOT / "docs/mockups/balatro/step26"
WELL, BOX, INK, DARK = (68, 76, 86), (49, 56, 64), (14, 16, 20), (30, 34, 40)
GOLD, WHITE, MUTED, GREEN = (255, 200, 72), (255, 255, 255), (170, 178, 188), (52, 168, 112)
ORANGE, BLUE, NAVY = (255, 150, 60), (110, 200, 240), pygame.Color(0, 0, 90)
COACHES = {
    "run": ("RUN HEAVY", "ground_and_pound", "Every run gains more yards."),
    "many": ("MANY PLAYS", "option_spread", "A play you haven't run this drive gains more yards."),
    "take": ("TAKEAWAYS", "ball_hawk", "Your defense takes the ball away more often."),
    "same": ("SAME CALL", "run_stop", "Repeating your last defense call makes it stronger."),
}


def text(s, words, size, color, **at):
    font = plain_font(size)
    for shift, ink in ((2, INK), (0, color)):
        pic = font.render(words, False, ink)
        s.blit(pic, pic.get_rect(**at).move(shift, shift))


def para(s, words, size, color, box, gap=4):
    font, lines, line = plain_font(size), [], ""
    for word in words.split():
        if font.size(f"{line} {word}".strip())[0] > box.w:
            lines.append(line)
            line = ""
        line = f"{line} {word}".strip()
    for i, line in enumerate((*lines, line)):
        text(s, line, size, color, topleft=(box.x, box.y + i * (font.get_height() + gap)))


def panel(s, r, edge=None, fill=BOX):
    pixel.rect(s, INK, r.move(0, 5), border_radius=8)
    if edge:
        pixel.rect(s, edge, r, border_radius=8)
        r = r.inflate(-8, -8)
    pixel.rect(s, fill, r, border_radius=8)


def button(s, r, words):
    panel(s, r, fill=GREEN)
    text(s, words, 24, WHITE, center=r.center)


def screen(title, note):
    s = opaque_surface((1280, 720))
    s.blit(turf_field(s.get_size()), (0, 0))
    text(s, title, 40, GOLD, topleft=(24, 14))
    text(s, note, 20, WHITE, topleft=(24, 62))
    return s


def each():
    s = screen("CHOOSE YOUR STAFF", "Pick one offense coach and one defense coach for the run.")
    for i, (key, picked) in enumerate((("run", True), ("many", False), ("take", False), ("same", True))):
        name, art, rule = COACHES[key]
        if i in (0, 2):
            text(s, "OFFENSE" if i == 0 else "DEFENSE", 24, ORANGE if i == 0 else BLUE,
                 topleft=(28 + i * 311, 98))
        card = R(24 + i * 306 + (i > 1) * 14, 132, 292, 466)
        panel(s, card, GOLD if picked else None)
        well = R(card.x + 16, card.y + 16, 260, 248)
        pixel.rect(s, WELL, well, border_radius=6)
        draw_coach_portrait(s, well.inflate(-20, -16), art, NAVY)
        text(s, name, 30, GOLD if picked else WHITE, topleft=(card.x + 18, well.bottom + 14))
        para(s, rule, 20, WHITE, R(card.x + 18, well.bottom + 60, 256, 90))
        if picked:
            text(s, "PICKED", 20, GOLD, midbottom=(card.centerx, card.bottom - 14))
    text(s, "YOUR STAFF: RUN HEAVY + SAME CALL", 24, WHITE, midleft=(28, 656))
    button(s, R(960, 628, 296, 56), "HIRE STAFF")
    pygame.image.save(s, OUT / "a-pick-each.png")


def pairs():
    s = screen("CHOOSE YOUR STAFF", "Pick one pair for the run.")
    for i, duo in enumerate((("run", "take"), ("many", "same"), ("run", "same"))):
        card = R(24 + i * 416, 104, 400, 590)
        panel(s, card, GOLD if i == 0 else None)
        for j, key in enumerate(duo):
            name, art, rule = COACHES[key]
            y = card.y + 18 + j * 246
            well = R(card.x + 16, y, 150, 224)
            pixel.rect(s, WELL, well, border_radius=6)
            draw_coach_portrait(s, well.inflate(-12, -12), art, NAVY)
            text(s, "DEFENSE" if j else "OFFENSE", 18, BLUE if j else ORANGE, topleft=(card.x + 182, y + 6))
            text(s, name, 24, WHITE, topleft=(card.x + 182, y + 32))
            para(s, rule, 20, WHITE, R(card.x + 182, y + 74, 202, 140))
        button(s, R(card.x + 16, card.bottom - 72, 368, 52), "HIRE PAIR")
    pygame.image.save(s, OUT / "b-pairs.png")


if __name__ == "__main__":
    each()
    pairs()
