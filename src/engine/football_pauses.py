"""What the strategy redesign has switched off until its replacement arrives.

The one place to pause or resume these: everything else asks here, so nothing paused
fires, is offered, or is shown anywhere. Read when used, never at import.
"""

from __future__ import annotations

from src.engine.football_enums import FootballCoachUpgradeKind

# Every player's perk, for both teams, until plan step 25. Read by ``FootballPlayerType.perk``.
PLAYER_PERKS_ON = False
# Every head coach's perk until plan step 26. Read by ``FootballCoachProfile.perk``.
HEAD_COACH_PERKS_ON = False
# Shop coaches that are not offered. Small Playbook (8 cards or fewer) would always be on:
# a run starts with 8 offensive cards.
PAUSED_SHOP_COACHES = frozenset((FootballCoachUpgradeKind.SMALL_PLAYBOOK_YARDS,))
