"""Writes rules/rival_names.gd: every rival's name and color, from the game's own list. From the project folder:

PYTHONDONTWRITEBYTECODE=1 .venv/bin/python godot/make/make_rivals.py
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from src.engine.football_ai_teams import AI_TEAM_CATALOG  # noqa: E402
from src.ui.football_ai_team_colors import opponent_colors  # noqa: E402

rows = []
for team in AI_TEAM_CATALOG:
    color = tuple(opponent_colors(team).primary)[:3]
    if color[2] > color[0] + 25 and color[2] > color[1] + 10:
        continue  # the trial's own team is blue
    rows.append('\t["%s", "%02x%02x%02x"],' % (team.name.upper(), *color))
(ROOT / "godot/rules/rival_names.gd").write_text(
    "extends RefCounted\n## Made by make/make_rivals.py: each rival's name and color.\nconst TEAMS := [\n" + "\n".join(rows) + "\n]\n")
print(len(rows), "rivals")
