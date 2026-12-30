"""The shop's own pictures, saved sharp and clear behind: the 14 assistant coaches, Bye Week's calendar, and a helmet for a rival's badge, whose
shell is gray so Godot can give it any team's color. Reads src/, writes only godot/art/assistants/ and godot/art/helmet/.

    SDL_VIDEODRIVER=dummy PYTHONDONTWRITEBYTECODE=1 .venv/bin/python godot/make/make_badges.py
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(Path(__file__).resolve().parent)]
import pygame  # noqa: E402

from redraw import redraw  # noqa: E402
from src.ui import coach_upgrade_art as art, main_menu_art as helmet  # noqa: E402

LARGE = 5  # the helmet's one dot


def save(picture, folder, name):
    (ROOT / "godot/art" / folder).mkdir(exist_ok=True)
    pygame.image.save(picture, ROOT / "godot/art" / folder / f"{name}.png")


def coaches():
    table = (ROOT / "godot/rules/shop_items.gd").read_text().split('"ASSISTANT": {')[1].split("}")[0]
    names = [name.lower().replace(" ", "_").replace("-", "_") for name in re.findall(r'"([^"]+)":', table)]
    for name in [*names, "bye_week"]:
        drawn = art.Art()
        art.PICTURES[name](drawn)
        save(drawn.s, "assistants", name)
    return len(names)


def helmets():
    base = helmet._helmet_layers()[0]
    shell, rest = pygame.Surface(base.get_size(), pygame.SRCALPHA), base.copy()
    for spot, light, clear in helmet._shell_dots():
        shell.set_at(spot, (*[min(255, 40 + light)] * 3, clear))
        shine = max(0, light - 201) * 2
        rest.set_at(spot, (255, 255, 255, shine))
    for name, picture in (("shell", shell), ("rest", rest)):
        save(redraw(picture, LARGE), "helmet", name)


if __name__ == "__main__":
    print(coaches(), "assistant coaches")
    helmets()
