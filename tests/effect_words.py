"""How an effect line reads in a test: its trigger, then its words, as a screen draws them."""

from __future__ import annotations

from src.engine.football_effect_lines import (
    EffectLine,
    coach_line,
    head_coach_line,
    perk_line,
)


def shown(line: EffectLine) -> str:
    """'RUN +2 yards': a line's tag and text one after the other."""
    return " ".join(part for part in (line.trigger, line.effect) if part)


def squeezed(text: str) -> str:
    """Without spaces, so wrapped lines compare the same."""
    return "".join(text.split())


def tells(texts, line: EffectLine) -> bool:
    """Whether these drawn texts (or this joined text) hold the whole line, tag and words together."""
    return squeezed(shown(line)) in squeezed(texts if isinstance(texts, str) else "".join(texts))


__all__ = ["coach_line", "head_coach_line", "perk_line", "shown", "squeezed", "tells"]
