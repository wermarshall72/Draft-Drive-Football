"""Saves the project's own pixel players in the trial teams' colors, for Godot to load. Reads src/, writes only godot/art/.

    SDL_VIDEODRIVER=dummy PYTHONDONTWRITEBYTECODE=1 .venv/bin/python godot/make/make_players.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import pygame  # noqa: E402

from src.ui import player_art as art  # noqa: E402
from src.ui.team_colors import uniform_colors  # noqa: E402

pygame.init()
OUT = ROOT / "godot" / "art" / "players"
NAVY, GOLD = uniform_colors((26, 40, 120), (255, 205, 40))
SKINS = ((141, 85, 54), (92, 56, 38), (224, 172, 125), (120, 72, 46))
names = ("lineman", "running_back", "quarterback", "wide_receiver", "defensive_line", "linebacker", "defensive_back", "cornerback")
for index, name in enumerate(names):
    pygame.image.save(art.player_sprite(name, NAVY, GOLD, SKINS[index % 4]), OUT / f"{name}.png")
