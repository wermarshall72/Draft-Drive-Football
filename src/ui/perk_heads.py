"""The 20 perk heads: one man for each player perk, whatever body he is on.

``scripts/process_perk_heads.py`` draws them onto the bodies from ``docs/art-sources/perk-heads/``;
``player_art.py`` shows the finished pictures. The skin tones match ``scripts/arcade_heads.py``.
"""

from src.engine.football_enums import FootballPlayerPerkKind as Perk

# Each face's own skin color, which his arms are matched to.
HEAD_SKIN = {
    Perk.BULLDOZER: (162, 90, 54), Perk.SKY_HIGH: (234, 150, 102), Perk.BROKEN_RECORD: (210, 126, 78),
    Perk.WILD_CARD: (238, 222, 206), Perk.SPARK_PLUG: (246, 198, 138), Perk.MONEYBAGS: (234, 174, 114),
    Perk.CLOCK_KILLER: (162, 90, 54), Perk.CLUTCH: (234, 150, 78), Perk.IRON_MAN: (198, 114, 66),
    Perk.HOME_RUN: (174, 90, 54),
    Perk.BRICK_WALL: (240, 150, 128), Perk.NO_FLY: (126, 66, 42), Perk.STUBBORN: (222, 138, 78),
    Perk.SHAPESHIFTER: (246, 162, 114), Perk.PICKPOCKET: (246, 222, 186), Perk.BOUNTY_HUNTER: (224, 134, 92),
    Perk.CLOSER: (150, 78, 42), Perk.LAST_STAND: (210, 138, 102), Perk.BRUISER: (234, 162, 102),
    Perk.BALL_HAWK: (222, 150, 78),
}
