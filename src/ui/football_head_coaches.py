"""What the human may read about a rival's head coaches: their name and one line, told from the
human's side. A rival's Same Defense or New Defense is only ever ``SECRET_COACH``: nothing may
tell the two apart. The lines themselves are ``football_effect_lines.head_coach_line``."""

from __future__ import annotations

from src.engine.football_coaches import FootballCoachProfile
from src.engine.football_effect_lines import EffectLine, head_coach_line

SECRET_COACH = "SECRET"
SECRET_COACH_LINE = EffectLine(None, "Their defense coach is secret.")


def rival_coach_name(coach: FootballCoachProfile) -> str:
    """What the human may read as the name of a rival's coach."""
    return SECRET_COACH if coach.secret else coach.name.upper()


def rival_coach_line(coach: FootballCoachProfile) -> EffectLine:
    return SECRET_COACH_LINE if coach.secret else head_coach_line(coach, rival=True)
