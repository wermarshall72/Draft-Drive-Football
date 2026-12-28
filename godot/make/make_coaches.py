"""The project's own head coaches, redrawn smooth at twice the size. Reads src/, writes only godot/art/coaches/.

    SDL_VIDEODRIVER=dummy PYTHONDONTWRITEBYTECODE=1 .venv/bin/python godot/make/make_coaches.py
"""
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(Path(__file__).resolve().parent)]
import pygame  # noqa: E402

from redraw import redraw  # noqa: E402
from src.ui.coach_art import _colored_coach  # noqa: E402

NAVY = (28, 60, 170)
STEP = 3  # their art pixels are 6 to 8 real ones, unevenly: every third pixel keeps them all


def save(name):
    whole = _colored_coach(name, NAVY)
    small = pygame.Surface((whole.get_width() // STEP, whole.get_height() // STEP), pygame.SRCALPHA)
    for x in range(small.get_width()):
        for y in range(small.get_height()):
            small.set_at((x, y), whole.get_at((x * STEP + 1, y * STEP + 1)))
    pygame.image.save(redraw(small, 2 * STEP, 0.85, 24), ROOT / "godot/art/coaches" / f"{name}.png")


if __name__ == "__main__":
    names = sorted(path.name[:-9] for path in (ROOT / "src/ui/assets/draft_coaches").glob("*_base.png"))
    with ProcessPoolExecutor(4) as pool:
        print(len(list(pool.map(save, names))), "coaches")
