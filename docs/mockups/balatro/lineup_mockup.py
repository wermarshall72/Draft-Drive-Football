"""Draws the suggested 16 head coaches for plan step 28. Reference only.

SDL_VIDEODRIVER=dummy .venv/bin/python docs/mockups/balatro/lineup_mockup.py
"""
from staff_mockup import (BLUE, GOLD, MUTED, NAVY, ORANGE, ROOT, WELL, WHITE, R, draw_coach_portrait, panel, para,
                          pixel, pygame, screen, text)

# name, portrait (None: needs a new picture), sentence, new in step 28
OFFENSE = (
    ("RUN HEAVY", "ground_and_pound", "Every run gains more yards.", False),
    ("MANY PLAYS", "option_spread", "A play you haven't run this drive gains more yards.", False),
    ("PASS HEAVY", "air_raid", "Every pass gains more yards.", True),
    ("SAME PLAY", "pro_style", "Running the same play again gains more yards.", True),
    ("STAR PLAYER", None, "Leading two plays in a row gains more yards.", True),
    ("BIG HAND", None, "You start every offensive drive with more cards.", True),
    ("BIG SAVER", None, "Unspent AP makes every play gain more yards.", True),
    ("4TH DOWN", None, "4th-down plays gain more, and kicks go farther.", True),
)
DEFENSE = (
    ("TAKEAWAYS", "ball_hawk", "Your defense takes the ball away more often.", False),
    ("SAME CALL", "run_stop", "Repeating your last defense call makes it stronger.", False),
    ("RUN WALL", "pressure_blitz", "Rival runs gain less, whatever your call.", True),
    ("PASS WALL", "coverage", "Rival passes gain less, whatever your call.", True),
    ("MANY CALLS", "balanced", "Changing your defense call each drive makes it stronger.", True),
    ("HAND RAID", None, "Rivals start every drive with fewer cards.", True),
    ("WEAR DOWN", None, "Every rival play tires its lead more.", True),
    ("LAST LINE", None, "Rival plays near your end zone gain less.", True),
)

s = screen("16 HEAD COACHES", "Three random ones a side each run. Gold names are new.")
from src.ui import coach_art

coach_art.COACH_PORTRAITS = {name: name for name in (
    "ground_and_pound", "option_spread", "air_raid", "pro_style", "run_stop", "pressure_blitz", "coverage",
    "ball_hawk", "balanced")}
for side, coaches in enumerate((OFFENSE, DEFENSE)):
    left = 24 + side * 624
    text(s, "DEFENSE" if side else "OFFENSE", 24, BLUE if side else ORANGE, topleft=(left + 4, 92))
    for i, (name, art, rule, new) in enumerate(coaches):
        card = R(left + i % 2 * 308, 124 + i // 2 * 146, 300, 136)
        panel(s, card)
        well = R(card.x + 8, card.y + 8, 82, 120)
        pixel.rect(s, WELL, well, border_radius=6)
        if art:
            draw_coach_portrait(s, well.inflate(-6, -6), art, NAVY)
        else:
            text(s, "NEW", 18, MUTED, center=(well.centerx, well.centery - 10))
            text(s, "ART", 18, MUTED, center=(well.centerx, well.centery + 12))
        text(s, name, 22, GOLD if new else WHITE, topleft=(card.x + 100, card.y + 10))
        para(s, rule, 16, WHITE, R(card.x + 100, card.y + 42, 192, 90), 3)
pygame.image.save(s, ROOT / "docs/mockups/balatro/step28/lineup.png")
