"""Week-13 rivals shared by the tests that only read them.

``build_rival`` is deterministic and its result is frozen, so tests that read the
same (seed, team, difficulty) rival share one build per worker. Tests that use
this are in the ``week13_rivals`` xdist group, so one worker builds each rival
once. Determinism tests must keep calling ``build_rival`` itself, and no test
that patches the shop or AI may use this cache.
"""

from functools import lru_cache

import pytest

from src.engine.football_ai_settings import FootballAIDifficulty
from src.engine.football_ai_shop import FootballRivalTeam, build_rival

shares_week13_rivals = pytest.mark.xdist_group("week13_rivals")


@lru_cache(maxsize=None)
def week13_rival(seed: int, team_id: str, difficulty: FootballAIDifficulty) -> FootballRivalTeam:
    return build_rival(seed, team_id, 13, difficulty)
