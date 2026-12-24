"""Convert green-screen player pictures into the packaged sprite layers.

    python scripts/process_player_art.py                      # the three defender stances
    python scripts/process_player_art.py quarterback=qb.png   # an older 768x768 picture

This offline tool needs only pygame. Every sprite is four same-size layers: ``base``
(outline, shoes, socks, grass), and the ``primary``, ``secondary``, and ``skin`` masks
the game tints. The source pictures are never changed.

The defender stances (plan step 24B) are 100x100 pixel-art drawings saved larger. Each
art pixel is read from the middle of its square, so blurry edges never get in, and is
drawn on the same grid as the older pictures. ``STANCES`` holds what each one needed.
"""

import sys
from dataclasses import dataclass
from pathlib import Path

import pygame

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "src/ui/assets/draft_players"
STANCE_SOURCES = ROOT / "docs/mockups/balatro/step24b"
LAYERS = ("base", "primary", "secondary", "skin")
SOURCE_SIZE = 768  # the older pictures' size, whose pixel grid every sprite shares
CROP = pygame.Rect(145, 110, 500, 540)

Color = tuple[int, int, int]
Box = tuple[int, int, int, int]  # left, top, right, bottom (the last two excluded)


def inside(x: int, y: int, box: Box | None) -> bool:
    return box is not None and box[0] <= x < box[2] and box[1] <= y < box[3]


def save_layers(layers: list[pygame.Surface], key: str, output: Path) -> None:
    for name, layer in zip(LAYERS, layers):
        pygame.image.save(layer, output / f"{key}_{name}.png")


# -- the defender stances: 100x100 art, any size ---------------------------------------

GRID = 100


@dataclass(frozen=True)
class Stance:
    """One picture's fixes, all in its own art pixels (column, row)."""

    source: str
    stripe: Box  # the helmet stripe
    pants: tuple[Box, ...]
    wristbands: tuple[Box, ...]  # those among the pants or below the knees
    shift: tuple[int, int]  # onto the older pictures' center and ground level
    drop_columns: frozenset[int] = frozenset()  # near copies of their neighbor
    drop_rows: frozenset[int] = frozenset()
    grass_trim: int = 0  # taken off each end of the grass
    fill: Box | None = None  # green showing through the face mask


STANCES = {
    "defensive_line": Stance(
        "d-line.png",
        stripe=(24, 20, 34, 29),
        pants=((69, 30, 82, 62), (66, 43, 70, 50), (43, 50, 70, 66)),
        wristbands=((56, 50, 61, 55), (22, 70, 28, 74)),
        shift=(5, 1),
        # Drawn about a tenth bigger than the others and too wide for the sprite.
        drop_columns=frozenset({38, 40, 43, 46, 51, 52, 60, 62, 64, 66}),
        drop_rows=frozenset({21, 23, 55, 57, 65}),
        grass_trim=4,
        fill=(22, 36, 26, 42),
    ),
    "linebacker": Stance(
        "linebacker.png",
        stripe=(38, 17, 49, 23),
        pants=((35, 50, 68, 67),),
        wristbands=(),
        shift=(1, 0),
        drop_rows=frozenset({81, 83, 85}),  # the grass is three pixels too deep
    ),
    "cornerback": Stance(
        "cornerback.png",
        stripe=(32, 17, 43, 23),
        pants=((39, 45, 67, 66),),
        wristbands=((53, 54, 57, 59),),
        shift=(2, 0),
    ),
}

# The older pictures' colors: every untinted art pixel becomes the closest one.
OUTLINE, WHITE = (34, 24, 43), (250, 250, 250)
SHOE_AND_SOCK_COLORS: tuple[Color, ...] = (
    OUTLINE, (55, 43, 61), (74, 62, 81), (97, 85, 103), (173, 168, 190), WHITE,
)
TRIM_COLORS: tuple[Color, ...] = ((176, 131, 183), (197, 166, 206), (216, 190, 220))
SOCK_TOP, SHOE_TOP = 65, 72  # rows: no trim color below the first, no uniform below the second
GRASS_COLORS: tuple[Color, ...] = ((88, 126, 68), (113, 163, 86), (68, 112, 66), (52, 104, 58), (42, 93, 54))
PRIMARY_SHADES = (100, 140, 180, 218)
SECONDARY_SHADES = (168, 210, 250)
SKIN_SHADES = (80, 100, 122, 150, 180, 202)


def _closest(color: Color, choices: tuple[Color, ...]) -> Color:
    return min(choices, key=lambda choice: sum((a - b) ** 2 for a, b in zip(color, choice)))


def _shade(value: float, shades: tuple[int, ...]) -> Color:
    shade = min(shades, key=lambda choice: abs(choice - value))
    return (shade, shade, shade)


def read_art(path: Path) -> list[list[Color]]:
    """The picture's art pixels: the median of the middle of each square."""
    source = pygame.image.load(path)
    if source.get_width() != source.get_height() or source.get_width() < GRID * 5:
        raise ValueError(f"{path}: expected a square picture at least {GRID * 5} pixels wide")
    size = source.get_width() / GRID

    def middle(index: int) -> range:
        return range(int((index + 0.3) * size), int((index + 0.7) * size) + 1)

    def art_pixel(column: int, row: int) -> Color:
        found = [source.get_at((x, y)) for y in middle(row) for x in middle(column)]
        return tuple(sorted(color[i] for color in found)[len(found) // 2] for i in range(3))

    return [[art_pixel(column, row) for column in range(GRID)] for row in range(GRID)]


def is_screen(color: Color) -> bool:
    return color[1] > 190 and color[0] < 100


def is_grass(color: Color) -> bool:
    red, green, blue = color
    return not is_screen(color) and green > red * 1.15 and green > blue * 1.15


def classify(color: Color, column: int, row: int, stance: Stance) -> tuple[int, Color] | None:
    """The layer an art pixel belongs to and its color there; None for the green screen."""
    if is_screen(color):
        return (0, OUTLINE) if inside(column, row, stance.fill) else None
    if is_grass(color):
        return 0, _closest(color, GRASS_COLORS)
    red, green, blue = color
    if row < SHOE_TOP and blue > red * 1.12 and blue > green * 1.5 and blue > 48:
        return 1, _shade(max(red, blue) * 1.68, PRIMARY_SHADES)
    if red > 85 and red > green * 1.15 and red > blue * 1.2 and blue <= green * 1.2:
        return 3, _shade(green * 1.35, SKIN_SHADES)
    wristband = any(inside(column, row, box) for box in stance.wristbands)
    pants = not wristband and any(inside(column, row, box) for box in stance.pants)
    stripe = inside(column, row, stance.stripe) and max(color) - min(color) < 38
    if min(color) > 90 and (pants or stripe):
        return 2, _shade(sum(color) / 3, SECONDARY_SHADES)
    trim = TRIM_COLORS if row < SOCK_TOP or wristband else ()
    return 0, _closest(color, SHOE_AND_SOCK_COLORS + trim)


def trim_grass(art: list[list[Color]], amount: int) -> None:
    """Pull both ends of the grass in, keeping their dark edge."""
    screen = art[0][0]
    for line in art:
        for step in (1, -1):
            ends = [column for column in range(GRID)[::step] if not is_screen(line[column])]
            run = []
            for column in ends:
                if not is_grass(line[column]) or (run and column != run[-1] + step):
                    break
                run.append(column)
            before = [line[column] for column in run]
            for index, column in enumerate(run):
                line[column] = before[index - amount] if index >= amount else screen


def close_outline(sprite: dict[tuple[int, int], tuple[int, Color]]) -> None:
    """Outline any uniform, skin, or light art pixel left open to the background."""
    for (column, row), (layer, color) in list(sprite.items()):
        if layer or (not is_grass(color) and max(color) > 100):
            for beside in ((column - 1, row), (column + 1, row), (column, row - 1), (column, row + 1)):
                sprite.setdefault(beside, (0, OUTLINE))


def process_stance(key: str, output: Path = OUTPUT, sources: Path = STANCE_SOURCES) -> None:
    stance = STANCES[key]
    art = read_art(sources / stance.source)
    if stance.grass_trim:
        trim_grass(art, stance.grass_trim)
    sprite: dict[tuple[int, int], tuple[int, Color]] = {}
    rows = [row for row in range(GRID) if row not in stance.drop_rows]
    columns = [column for column in range(GRID) if column not in stance.drop_columns]
    for new_row, row in enumerate(rows, stance.shift[1]):
        for new_column, column in enumerate(columns, stance.shift[0]):
            found = classify(art[row][column], column, row, stance)
            if found is not None:
                sprite[new_column, new_row] = found
    close_outline(sprite)
    layers = [pygame.Surface(CROP.size, pygame.SRCALPHA, 32) for _ in LAYERS]
    size = SOURCE_SIZE / GRID
    for (column, row), (layer, color) in sprite.items():
        left, right = round(column * size), round((column + 1) * size)
        top, bottom = round(row * size), round((row + 1) * size)
        box = pygame.Rect(left - CROP.left, top - CROP.top, right - left, bottom - top)
        if not layers[layer].get_rect().contains(box):
            raise ValueError(f"{key}: art pixel {column, row} falls outside the sprite")
        layers[layer].fill((*color, 255), box)
    save_layers(layers, key, output)


# -- the older pictures: 768x768 sources, not kept in the repository -------------------

@dataclass(frozen=True)
class Picture:
    pants_top: int
    helmet_top_end: int
    ball: Box | None = None
    held: bool = False  # the ball is held against the body, so colors show around it


PICTURES = {
    "quarterback": Picture(390, 181, (170, 140, 290, 235)),
    "running_back": Picture(390, 181, (265, 315, 380, 390), held=True),
    "wide_receiver": Picture(390, 181, (515, 120, 630, 220)),
    "lineman": Picture(380, 217),
    "defensive_back": Picture(385, 181),
    "heisman": Picture(365, 181, (270, 315, 360, 385), held=True),
}


def process_picture(key: str, path: str, output: Path = OUTPUT) -> None:
    picture = PICTURES[key]
    source = pygame.image.load(path)
    if source.get_size() != (SOURCE_SIZE, SOURCE_SIZE):
        raise ValueError(f"{path}: expected a {SOURCE_SIZE}x{SOURCE_SIZE} source image")
    layers = [pygame.Surface(CROP.size, pygame.SRCALPHA, 32) for _ in LAYERS]
    for y in range(CROP.top, CROP.bottom):
        for x in range(CROP.left, CROP.right):
            r, g, b, _ = source.get_at((x, y))
            point = (x - CROP.left, y - CROP.top)
            # The grass is muted green; only remove the saturated green screen.
            if (g > (100 if y < 540 else 175)
                    and g > r * 1.4 and g > b * 1.4):
                continue
            football = inside(x, y, picture.ball)
            if ((not football or picture.held)
                    and b > r * 1.12 and b > g * 1.5
                    and b > 48 and r > 20):
                shade = min(255, round(max(r, b) * 1.8))
                layers[1].set_at(point, (shade, shade, shade, 255))
            elif ((not football or (picture.held and g > r * 0.65))
                  and y < 600 and r > 80 and g > 45
                  and r > g * 1.15 and g > b * 1.18):
                shade = min(255, round(g * 1.35))
                layers[3].set_at(point, (shade, shade, shade, 255))
            elif (not football and max(r, g, b) - min(r, g, b) < 38
                  and min(r, g, b) > 105
                  and ((picture.pants_top <= y < 515 and 220 < x < 510)
                       or (y < picture.helmet_top_end and 380 < x < 525))):
                shade = round((r + g + b) / 3)
                layers[2].set_at(point, (shade, shade, shade, 255))
            else:
                layers[0].set_at(point, (r, g, b, 255))
    save_layers(layers, key, output)


def main(arguments: list[str]) -> None:
    pictures = [argument.partition("=") for argument in arguments]
    if any(key not in PICTURES or not path for key, _, path in pictures):
        raise SystemExit(f"{__doc__}\nOlder pictures: {', '.join(PICTURES)}")
    for key, _, path in pictures:
        process_picture(key, path)
    if not pictures:
        for key in STANCES:
            process_stance(key)


if __name__ == "__main__":
    main(sys.argv[1:])
