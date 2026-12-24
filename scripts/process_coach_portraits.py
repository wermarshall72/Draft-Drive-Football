"""Turn one head coach picture into the game's two portrait layers.

    .venv/bin/python scripts/process_coach_portraits.py SOURCE NAME [--output FOLDER]
    .venv/bin/python scripts/process_coach_portraits.py --tidy NAME

SOURCE is a picture of any size: a coach standing on a patch of grass, on a green screen
(#00FF00), with the clothing that takes the team's color in magenta (#FF00FF). Neither color
has to be exact. NAME is the portrait's name in ``src/ui/coach_art.py``. It writes
``NAME_base.png`` (everything that keeps its own color) and ``NAME_primary.png`` (the
clothing in gray, which the game multiplies by the team's color).

Edges are unmixed rather than cut: a pixel that is part outline and part green screen becomes
a part-transparent outline pixel with no green left in it, and one that is part clothing and
part something else is shared between the layers. Nothing is redrawn. The originals are in
``docs/art-sources/head-coaches/``.

The nine older portraits came from other pictures, which an earlier version of this script
handled (git history). ``--tidy`` takes the leftover pink and green out of one of those,
already split, and brings dull clothing up to full brightness.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import pygame

DEFAULT_OUTPUT = Path(__file__).resolve().parents[1] / "src" / "ui" / "assets" / "draft_coaches"
# Every new portrait is this tall from the top of the head to the bottom of the grass, as
# "balanced" is. The game scales by height, so the coaches stand equally tall.
PORTRAIT_HEIGHT = 667
GRASS_ZONE = 0.75  # grass is only looked for below this share of the coach's height
SPECK = 14  # loose islands of this many pixels or fewer are dust
SOLID_CLOTH = 0.55  # at least this magenta: all clothing
FAINT_CLOTH = 0.12  # less than this: none
MISSED_CLOTH = 0.42  # ``--tidy``: magenta enough to have been clothing
SCRAP = 300  # ``--tidy``: a smaller loose piece of clothing isn't any

Pixel = tuple[int, int, int, int]
CLEAR: Pixel = (0, 0, 0, 0)


def _byte(value: float) -> int:
    return max(0, min(255, round(value)))


def is_screen(r: int, g: int, b: int) -> bool:
    """Plain green screen, exact or not."""
    return g > 150 and g > r * 2.4 and g > b * 2.4


def is_grass(r: int, g: int, b: int) -> bool:
    """The olive greens of the grass: far more red in them than the green screen has."""
    return g > 45 and r >= 0.45 * g and g > r * 1.08 and g > b * 1.25


def magenta_share(r: int, g: int, b: int) -> float:
    """How much of a color is magenta clothing, whatever its shade: 0 to 1. Skin, wood,
    metal, and paper all come out at or near 0."""
    return max(0.0, (min(r, b) - g) / max(r, b, 1))


def split_pixel(r: int, g: int, b: int, *, in_grass: bool) -> tuple[Pixel, Pixel]:
    """One source pixel as its (own color, team-color shade) pixels."""
    if is_screen(r, g, b):
        # Its last trace of outline, if any: green screen is 255 green and nothing else.
        alpha = 1.0 - (g - max(r, b)) / 255.0
        return ((0, 0, 0, _byte(255 * alpha)) if alpha > 0.12 else CLEAR), CLEAR
    if in_grass and is_grass(r, g, b):
        return (r, min(g, _byte(r * 1.6)), b, 255), CLEAR
    if g > max(r, b):
        spill = g - max(r, b)
        if r < 0.45 * g:  # an edge against the green screen
            alpha = max(0.05, 1.0 - spill / 255.0)
            red, blue = _byte(r / alpha), _byte(b / alpha)
            green = _byte(red * 1.25) if in_grass and red > 50 else max(red, blue)
            return (red, green, blue, _byte(255 * alpha)), CLEAR
        g = max(r, b)  # green light on something solid
    share = magenta_share(r, g, b)
    shade = max(r, b)
    if share >= SOLID_CLOTH:
        # Black underneath, so a softened edge never lets the background through.
        return (0, 0, 0, 255), (shade, shade, shade, 255)
    if share > FAINT_CLOTH and shade > 40:
        rest = tuple(_byte((value - share * full) / (1.0 - share))
                     for value, full in ((r, shade), (g, 0), (b, shade)))
        return (*rest, 255), (shade, shade, shade, _byte(255 * share))
    extra = max(0, min(r, b) - g) if share > 0.04 else 0  # a trace of pink
    return (r - extra, g, b - extra, 255), CLEAR


def _figure(image: pygame.Surface) -> pygame.Rect:
    """The box around everything that isn't green screen (specks aside)."""
    solid = pygame.mask.Mask(image.get_size())
    for y in range(image.get_height()):
        for x in range(image.get_width()):
            if not is_screen(*image.get_at((x, y))[:3]):
                solid.set_at((x, y))
    biggest = solid.connected_component()
    if not biggest.count():
        raise ValueError("Nothing but green screen in this picture.")
    return biggest.get_bounding_rects()[0]


def _shrink(layer: pygame.Surface, size: tuple[int, int]) -> pygame.Surface:
    """Resized with averaged edges, without colors leaking out of clear pixels."""
    small = pygame.transform.smoothscale(layer.premul_alpha(), size)
    for y in range(size[1]):
        for x in range(size[0]):
            r, g, b, a = small.get_at((x, y))
            if a < 10:
                small.set_at((x, y), CLEAR)
            elif a < 255:
                small.set_at((x, y), tuple(min(255, value * 255 // a) for value in (r, g, b)) + (a,))
    return small


def split(image: pygame.Surface) -> tuple[pygame.Surface, pygame.Surface]:
    """The (own colors, team-color shades) layers of a source picture, cropped to the
    coach and ``PORTRAIT_HEIGHT`` tall."""
    area = _figure(image)
    grass_from = area.top + round(area.height * GRASS_ZONE)
    base = pygame.Surface(area.size, pygame.SRCALPHA)
    cloth = pygame.Surface(area.size, pygame.SRCALPHA)
    for y in range(area.height):
        for x in range(area.width):
            r, g, b = image.get_at((area.left + x, area.top + y))[:3]
            own, team = split_pixel(r, g, b, in_grass=area.top + y >= grass_from)
            base.set_at((x, y), own)
            cloth.set_at((x, y), team)
    for island in pygame.mask.from_surface(base, 20).connected_components():
        if island.count() <= SPECK:
            for rect in island.get_bounding_rects():
                for y in range(rect.top, rect.bottom):
                    for x in range(rect.left, rect.right):
                        if island.get_at((x, y)):
                            base.set_at((x, y), CLEAR)
                            cloth.set_at((x, y), CLEAR)
    size = round(area.width * PORTRAIT_HEIGHT / area.height), PORTRAIT_HEIGHT
    return _shrink(base, size), _shrink(cloth, size)


def _near_edge(shape: pygame.Mask, x: int, y: int) -> bool:
    width, height = shape.get_size()
    return any(
        not (0 <= x + dx < width and 0 <= y + dy < height) or not shape.get_at((x + dx, y + dy))
        for dx in (-2, 0, 2) for dy in (-2, 0, 2)
    )


def tidy(base: pygame.Surface, cloth: pygame.Surface) -> tuple[pygame.Surface, pygame.Surface]:
    """An older portrait's layers with their color leftovers gone. The picture itself, its
    size, and its outline stay as they are."""
    base, cloth = base.copy(), cloth.copy()
    size = width, height = base.get_size()
    shape = pygame.mask.from_surface(base)
    shape.draw(pygame.mask.from_surface(cloth), (0, 0))
    places = [(x, y) for y in range(height) for x in range(width) if shape.get_at((x, y))]
    # Scraps of clothing loose on something else (ink on a play sheet) are not clothing.
    worn = pygame.mask.from_surface(cloth)
    for scrap in worn.connected_components():
        if scrap.count() < SCRAP:
            worn.erase(scrap, (0, 0))
            for x, y in places:
                if scrap.get_at((x, y)):
                    shade = cloth.get_at((x, y))[0] // 3
                    base.set_at((x, y), (shade, shade, shade, 255))
                    cloth.set_at((x, y), CLEAR)
    # Magenta the first split missed is clothing when it touches the rest of it.
    missed = pygame.mask.Mask(size)
    for x, y in places:
        r, g, b, a = base.get_at((x, y))
        if a and max(r, b) > 50 and magenta_share(r, g, b) >= MISSED_CLOTH:
            missed.set_at((x, y))
    for patch in missed.connected_components(20):
        around = patch.convolve(pygame.mask.Mask((5, 5), fill=True))
        if around.overlap_area(worn, (2, 2)) >= 8:
            for x, y in places:
                if patch.get_at((x, y)):
                    r, _g, b, a = base.get_at((x, y))
                    cloth.set_at((x, y), (max(r, b),) * 3 + (a,))
                    base.set_at((x, y), CLEAR)
    shades = sorted(cloth.get_at(place)[0] for place in places if cloth.get_at(place)[3])
    gain = 255 / shades[int(len(shades) * 0.9)]
    for x, y in places:
        shade, _g, _b, a = cloth.get_at((x, y))
        if a:
            cloth.set_at((x, y), (_byte(shade * gain),) * 3 + (a,))
        r, g, b, a = base.get_at((x, y))
        if not a:
            continue
        pink = max(0, min(r, b) - g)
        r, b = r - pink, b - pink
        if g > 1.7 * max(r, b) and _near_edge(shape, x, y):
            g = _byte(1.7 * max(r, b))
        base.set_at((x, y), (r, g, b, a))
    return base, cloth


def _save(layers: tuple[pygame.Surface, pygame.Surface], name: str, output: Path) -> None:
    output.mkdir(parents=True, exist_ok=True)
    for layer, kind in zip(layers, ("base", "primary")):
        pygame.image.save(layer, output / f"{name}_{kind}.png")


def process(source: Path, name: str, output: Path = DEFAULT_OUTPUT) -> None:
    _save(split(pygame.image.load(source)), name, output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("source", type=Path, nargs="?")
    parser.add_argument("name", help="the portrait's name, such as star_player")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--tidy", action="store_true", help="clean up a portrait that is already split")
    options = parser.parse_args()
    if options.tidy:
        _save(tidy(*(pygame.image.load(DEFAULT_OUTPUT / f"{options.name}_{kind}.png")
                     for kind in ("base", "primary"))), options.name, options.output)
    elif options.source is None:
        parser.error("name the picture to process, or use --tidy")
    else:
        process(options.source, options.name, options.output)
