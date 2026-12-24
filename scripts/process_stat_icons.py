"""Prepare the supplied green-screen power and stamina icons, and draw the Big Play bolt.

With no arguments only the bolt is drawn; it needs no source image.
"""

import sys
from collections import deque
from pathlib import Path

import pygame

OUTPUT = Path(__file__).resolve().parents[1] / "src/ui/assets/stat_icons"
NAMES = ("power.png", "stamina.png")
ICON_SIZE = 128


def _is_key_green(color: pygame.Color) -> bool:
    return color.g > 150 and color.g > color.r * 1.6 and color.g > color.b * 1.6


def process(source_path: str, output_path: Path) -> None:
    source = pygame.image.load(source_path)
    width, height = source.get_size()
    background = bytearray(width * height)
    queue: deque[tuple[int, int]] = deque()
    for x in range(width):
        queue.extend(((x, 0), (x, height - 1)))
    for y in range(height):
        queue.extend(((0, y), (width - 1, y)))
    # Flood from the border so green artwork enclosed by outlines (the battery
    # charge) survives while the connected backdrop is removed.
    while queue:
        x, y = queue.popleft()
        if not (0 <= x < width and 0 <= y < height) or background[y * width + x]:
            continue
        if not _is_key_green(source.get_at((x, y))):
            continue
        background[y * width + x] = 1
        queue.extend(((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)))

    result = pygame.Surface((width, height), pygame.SRCALPHA, 32)
    for y in range(height):
        for x in range(width):
            if not background[y * width + x]:
                result.set_at((x, y), source.get_at((x, y)))
    bounds = result.get_bounding_rect()
    if not bounds:
        raise ValueError(f"No foreground found in {source_path}.")
    cropped = result.subsurface(bounds)
    scale = ICON_SIZE / max(cropped.get_size())
    size = tuple(max(1, round(dimension * scale)) for dimension in cropped.get_size())
    output_path.parent.mkdir(parents=True, exist_ok=True)
    pygame.image.save(pygame.transform.scale(cropped, size), output_path)


# The Big Play lightning bolt, 8 pixels a dot: k outline, w highlight, b blue, d shade.
BOLT = (
    ".....kkkkkkk",
    "....kwbbbbdk",
    "....kwbbbdk.",
    "...kwbbbbdk.",
    "...kwbbbdk..",
    "..kwbbbbdkkk",
    "..kwbbbbbbdk",
    "..kkkkbbbdk.",
    ".....kbbdk..",
    "....kwbbk...",
    "....kbbdk...",
    "...kwbdk....",
    "...kbdk.....",
    "..kwdk......",
    "..kdk.......",
    "..kk........",
)
# Each letter's color at the top and at the bottom of the bolt.
BOLT_COLORS = {
    "k": ((18, 22, 40), (18, 22, 40)), "w": ((240, 254, 255), (168, 232, 255)),
    "b": ((112, 220, 255), (36, 160, 246)), "d": ((40, 146, 236), (16, 92, 190)),
}


def draw_bolt(output_path: Path) -> None:
    dot = ICON_SIZE // len(BOLT)
    result = pygame.Surface((dot * len(BOLT[0]), ICON_SIZE), pygame.SRCALPHA, 32)
    for y, row in enumerate(BOLT):
        for x, letter in enumerate(row):
            if letter in BOLT_COLORS:
                # Two shades a dot, like the other icons' shading.
                for half in range(2):
                    share = (2 * y + half) / (2 * len(BOLT) - 1)
                    color = [round(a + (b - a) * share) for a, b in zip(*BOLT_COLORS[letter])]
                    result.fill(color, (x * dot, y * dot + half * dot // 2, dot, dot // 2))
    pygame.image.save(result.subsurface(result.get_bounding_rect()), output_path)


if __name__ == "__main__":
    if len(sys.argv) not in (1, 3):
        raise SystemExit("Pass the power and stamina source image paths, in that order, or nothing.")
    draw_bolt(OUTPUT / "big_play.png")
    for path, name in zip(sys.argv[1:], NAMES):
        process(path, OUTPUT / name)
