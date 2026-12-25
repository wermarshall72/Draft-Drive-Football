"""Draw every player picture the game shows, in the approved arcade look.

    python scripts/process_perk_heads.py                       # everything
    python scripts/process_perk_heads.py --pose quarterback    # one pose

This offline tool needs only pygame, and never changes an original: the heads in
``docs/art-sources/perk-heads/`` and the uniforms in ``src/ui/assets/draft_players/``. The look
is ``docs/art-sources/arcade-look/`` (a frozen reference: nothing here reads it).

For each pose it writes a bare-headed body, one picture for every head that goes on it (head,
neck, collar, the shadow they throw, and the hands in front), and the three helmets. The team's
colors are never painted in: a ``_tint`` picture beside each one says where they go
(``arcade_paint.py``). ``arcade_bodies.py`` holds what each body needed, ``arcade_heads.py`` what
each head did.
"""

from __future__ import annotations

import argparse
import math
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import pygame

sys.path.insert(0, str(Path(__file__).resolve().parent))

from arcade_bodies import bare_body
from arcade_heads import DOT, EYES, GRID, HEADS, MARGIN, SIZE as HEAD_SCALE, Head, head_and_neck
from arcade_helmet import TIERS, helmet
from arcade_paint import HALF, OUTLINE, SCALE, SIZE, TOP, Art, smooth_cells, soft_dots

OUTPUT = Path(__file__).resolve().parents[1] / "src/ui/assets/players"
WINDOW = pygame.Rect(75, 62, 365, 428)  # the part of a drawn picture the game keeps
TRIM, TRIM_LIGHT = (176, 131, 183), (216, 190, 220)

HELMETED = Head((0, 0, 0), (), (0, 0), start=(300, 700))  # under a helmet: anyone, in his own skin tone
OFFENSE, DEFENSE = tuple(HEADS)[:10], tuple(HEADS)[10:]


@dataclass(frozen=True)
class Pose:
    """How a head sits on one body, in cells and degrees."""

    body: str
    neck: tuple[float, float]  # the middle of the collar
    heads: tuple[str, ...]
    left: bool = False  # drawn facing left
    mirrored: bool = False  # ... or drawn facing right and turned round when finished
    lean: float = 0  # the shoulders' slope
    slant: float = 0  # how far forward the head sits
    tilt: float = 0  # the head's own nod
    drop: float = 1.12  # how far above the collar the head sits: less than 1 hides the neck
    curved: bool = True  # a drawn neck, or the picture's own


POSES = {
    "quarterback": Pose("quarterback", (53, 31), OFFENSE, curved=False),
    "running_back": Pose("running_back", (52, 30), OFFENSE, curved=False),
    "wide_receiver": Pose("wide_receiver", (50, 31), OFFENSE, curved=False),
    "lineman": Pose("lineman", (59.5, 40), OFFENSE, lean=24, slant=0.35, tilt=7, drop=0.75),
    "defensive_line": Pose("defensive_line", (41.5, 37), DEFENSE, left=True, lean=24, slant=0.35, tilt=7, drop=0.75),
    "linebacker": Pose("linebacker", (48.5, 31), DEFENSE, left=True, lean=10, slant=0.22, tilt=2),
    "cornerback": Pose("cornerback", (46.5, 31), DEFENSE, left=True, lean=14, slant=0.28, tilt=3),
    "defensive_back": Pose("defensive_back", (49, 30), DEFENSE, mirrored=True, lean=4, slant=0.08),
    "heisman": Pose("heisman", (52, 30), OFFENSE, curved=False),
    "heisman_left": Pose("heisman", (52, 30), DEFENSE, mirrored=True, lean=4, slant=0.08),
    "close_up": Pose("defensive_back", (52, 30), OFFENSE, curved=False),
}


@lru_cache(maxsize=None)
def body_art(key: str) -> tuple[Art, Art | None]:
    cells, front = bare_body(key)
    return smooth_cells(cells), smooth_cells(front) if front else None


# -- heads ----------------------------------------------------------------------------------


def _curved_neck(neck: Art, top_back, top_front, end_back, end_front, up, skin) -> None:
    """A smooth neck from the skull to the collar, round and in the jaw's shadow. With no
    ``skin`` the game tints it."""
    vector = pygame.Vector2
    detail, steps, strips = 3, 60, 26
    length = (end_back - top_back).length()

    def curve(a, b, c, d) -> list[pygame.Vector2]:
        return [a * (1 - t) ** 3 + b * 3 * t * (1 - t) ** 2 + c * 3 * t * t * (1 - t) + d * t ** 3
                for t in (step / steps for step in range(steps + 1))]

    back = curve(top_back, top_back + vector(0.02, 1) * length * 0.35, end_back + up * length * 0.35, end_back)
    throat = curve(top_front, top_front + vector(-0.35, 1) * 12, end_front + up * 12, end_front)
    xs, ys = [p.x for p in back + throat], [p.y for p in back + throat]
    left, top = int(min(xs) - 6), int(min(ys) - 6)
    size = int(max(xs) - left + 12), int(max(ys) - top + 24)
    big = pygame.Surface((size[0] * detail, size[1] * detail), pygame.SRCALPHA)
    tinted = skin is None
    if skin is None:
        skin, dark = (0, 0, HALF), (0, 0, HALF * 0.48)
    else:
        dark = tuple(int(part * share) for part, share in zip(skin, (0.58, 0.44, 0.40)))

    def at(point) -> tuple[float, float]:
        return (point.x - left) * detail, (point.y - top) * detail

    for strip in range(strips):
        middle, start, end = (strip + 0.5) / strips, strip / strips, min(1, (strip + 1.35) / strips)
        light = (0.62 + 0.38 * math.sin(min(1, middle / 0.42) * math.pi / 2) if middle < 0.42
                 else 1 - 0.75 * ((middle - 0.42) / 0.58) ** 1.1)
        for step in range(steps):
            under_jaw = max(0, 1 - step / 42) * 0.42 * max(0, middle - 0.05)
            share = max(0, min(1, light - under_jaw))
            color = tuple(int(d + (s - d) * share) for d, s in zip(dark, skin))
            corners = [back[i].lerp(throat[i], t) for t, i in ((start, step), (end, step), (end, step + 1), (start, step + 1))]
            pygame.draw.polygon(big, color, [at(point) for point in corners])
    root = -up * 16
    pygame.draw.polygon(big, dark, [at(p) for p in (end_back, end_front, end_front + root, end_back + root)])
    for line, thick in ((back, 1.7), (throat, 1.4)):
        for point in line:
            pygame.draw.circle(big, (0, 0, 0) if tinted else (34, 20, 26), at(point), detail * thick)
    drawn = pygame.transform.gaussian_blur(pygame.transform.smoothscale(big, size), 1)
    neck.blit(Art(_blank(drawn), drawn) if tinted else Art(drawn, _blank(drawn)), (left, top))


def _head_pieces(name: str, pose: Pose) -> tuple[Art, Art, pygame.Vector2]:
    """The head and the neck on one square canvas, turned for the pose, and where the middle of
    the neck's foot is, from the canvas's middle."""
    vector, head = pygame.Vector2, HEADS.get(name, HELMETED)
    face, own_neck, scale = (helmet(name), None, HEAD_SCALE) if name in TIERS else head_and_neck(name)
    side = face.base.get_width()
    canvas, corner = (2 * side, 2 * side), side // 2
    head_art, neck = Art.empty(canvas), Art.empty(canvas)
    head_art.blit(face, (corner, corner))

    def at(x: float, y: float) -> pygame.Vector2:  # a place on the original picture
        return vector(x + MARGIN * DOT, y + MARGIN * DOT) * scale

    chin = at(520 + (head.eyes[0] - EYES[0]) * 0.6, head.chin)
    middle = vector(corner - side)
    if own_neck is not None and not pose.curved:
        neck.blit(own_neck, (corner, corner))
        foot = chin + middle
    else:
        jaw = int((740 + MARGIN * DOT) * scale)
        drop = (chin.y - jaw) * pose.drop
        foot = vector(chin.x - pose.slant * drop, jaw + drop) + middle
        angle = math.radians(pose.lean - pose.tilt)
        across, up = vector(math.cos(angle), math.sin(angle)), vector(math.sin(angle), -math.cos(angle))
        wide, end = across * 5.4 * SCALE, foot + vector(side) - up * 2
        shift = vector(corner)
        _curved_neck(neck, at(*head.start) + shift, at(640 + (head.eyes[0] - EYES[0]) * 0.6, head.chin - 70) + shift,
                     end - wide, end + wide, up, None if name in TIERS else head.skin)
    if pose.tilt:
        head_art, neck = (art.each(lambda half: pygame.transform.rotozoom(half, -pose.tilt, 1)) for art in (head_art, neck))
        foot = foot.rotate(pose.tilt)
    if pose.left:
        head_art, neck = (art.each(lambda half: pygame.transform.flip(half, True, False)) for art in (head_art, neck))
        foot.x = -foot.x
    return head_art, neck, foot


class Collar:
    """The jersey's opening: an ellipse around the neck's foot, sloping with the shoulders."""

    def __init__(self, pose: Pose) -> None:
        self.middle = ((pose.neck[0] + 0.5) * SCALE, (pose.neck[1] + TOP + 1) * SCALE)
        self.radii = (5.4 * SCALE, 2.9 * SCALE) if pose.lean < 20 else (5.5 * SCALE, 2.7 * SCALE)
        self.way = -1 if pose.left else 1
        self.cos, self.sin = math.cos(math.radians(pose.lean)), math.sin(math.radians(pose.lean))

    def hides(self, x: int, y: int) -> bool:
        """Whether the jersey's front covers a neck here."""
        across, down = self.way * (x - self.middle[0]), y - self.middle[1]
        along, below = across * self.cos + down * self.sin, down * self.cos - across * self.sin
        wide, deep = self.radii
        return below > (deep * math.sqrt(1 - (along / wide) ** 2) if abs(along) < wide else -2)

    def place(self, degrees: int, down: float, wide: float = 1, deep: float = 1) -> tuple[float, float]:
        angle = math.radians(degrees)
        along, below = self.radii[0] * wide * math.cos(angle), self.radii[1] * deep * math.sin(angle) + down
        return (100 + self.way * (along * self.cos - below * self.sin), 100 + along * self.sin + below * self.cos)

    def draw(self, art: Art, dots) -> None:
        """Round dots on the collar's own 200-pixel square, over ``art``."""
        rim = soft_dots((200, 200), dots)
        art.blit(Art(rim, _blank(rim)), (round(self.middle[0]) - 100, round(self.middle[1]) - 100))

    def rim(self, color, light, thick: float, down: float = 0):
        for degrees in range(0, 181, 3):
            share = (math.cos(math.radians(degrees)) + 1) / 2
            yield (tuple(int(a + (b - a) * share) for a, b in zip(color, light)),
                   self.place(degrees, down), thick / 2)

    def beads(self, light, color):
        for degrees in range(0, 181, 9):
            x, y = self.place(degrees, 4, 1.12, 1.9)
            yield from (((40, 24, 20), (x, y), 4), (color, (x, y), 3), (light, (x - 0.5, y - 1), 1.5))


def _blank(picture: pygame.Surface) -> pygame.Surface:
    """No team colors, with the picture's alpha."""
    blank = picture.copy()
    blank.fill((0, 0, 0, 255), special_flags=pygame.BLEND_RGBA_MULT)
    return blank


def _shadow(head: pygame.Surface, at: tuple[int, int], pose: Pose, collar: Collar) -> Art:
    """What the head throws on the body, and on nothing else."""
    dark = pygame.Surface(SIZE, pygame.SRCALPHA)
    dark.blit(pygame.mask.from_surface(head, 120).to_surface(setcolor=(20, 10, 40, 150), unsetcolor=(0, 0, 0, 0)),
              (at[0], at[1] + 9))
    dark = pygame.transform.gaussian_blur(dark, 5)
    middle = int(collar.middle[1])
    kept = pygame.mask.from_surface(body_art(pose.body)[0].base, 254)
    kept.erase(pygame.Mask((SIZE[0], middle - 60), fill=True), (0, 0))
    kept.erase(pygame.Mask((SIZE[0], SIZE[1] - middle - 130), fill=True), (0, middle + 130))
    shadow = kept.to_surface(setsurface=dark, unsetcolor=(0, 0, 0, 0))
    front = body_art(pose.body)[1]
    if front is not None:  # an arm in front of the head is out of its shadow
        light = front.base.copy()
        light.fill((255, 255, 255, 0), special_flags=pygame.BLEND_RGBA_MAX)
        clear = pygame.Surface(SIZE, pygame.SRCALPHA)
        clear.fill((255, 255, 255, 255))
        clear.blit(light, (0, 0), special_flags=pygame.BLEND_RGBA_SUB)
        clear.fill((255, 255, 255, 0), special_flags=pygame.BLEND_RGBA_MAX)
        shadow.blit(clear, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    return Art(shadow, _blank(shadow))


def _corner(pose: Pose, foot: pygame.Vector2) -> pygame.Vector2:
    """Where the middle of a head's canvas goes, so its neck's foot is in the collar."""
    x, y = Collar(pose).middle
    return pygame.Vector2(x, y + 0.6 * SCALE) - foot


def dress(name: str, key: str) -> Art:
    """Everything one head, or a helmet (one of ``TIERS``), adds to its body."""
    pose, head = POSES[key], HEADS.get(name, HELMETED)
    collar = Collar(pose)
    face, neck, foot = _head_pieces(name, pose)
    middle, side = _corner(pose, foot), face.base.get_width()
    at = round(middle.x - side / 2), round(middle.y - side / 2)
    box = neck.base.get_bounding_rect()
    neck.clear((x, y) for y in range(box.top, box.bottom) for x in range(box.left, box.right)
               if collar.hides(at[0] + x, at[1] + y))
    art = Art.empty(SIZE)
    art.blit(neck, at)
    collar.draw(art, collar.rim(OUTLINE, OUTLINE, 7.5))
    collar.draw(art, collar.rim(TRIM, TRIM_LIGHT, 5, 1))
    if head.chain:
        collar.draw(art, collar.beads(*head.chain))
    art.blit(face, at)
    front = body_art(pose.body)[1]
    if front is not None:  # only over the head's own parts: the body has the rest of the arm
        behind = pygame.mask.from_surface(art.base, 0)
        art.blit(front.each(lambda half: behind.to_surface(setsurface=half, unsetcolor=(0, 0, 0, 0))))
    whole = _shadow(face.base, at, pose, collar)
    whole.blit(art)
    return finish(whole, pose, head.skin if name in HEADS else None)


def finish(art: Art, pose: Pose, skin=None) -> Art:
    """Facing the way the game shows it, cut to what the game keeps, in the head's skin tone."""
    if skin is not None:
        tone = art.tint.copy()
        tone.fill((0, 0, 255, 255), special_flags=pygame.BLEND_RGBA_MULT)
        base, tint = art.base.copy(), art.tint.copy()
        box = tone.get_bounding_rect()
        for y in range(box.top, box.bottom):
            for x in range(box.left, box.right):
                level = tone.get_at((x, y))[2]
                if level:
                    r, g, b, a = base.get_at((x, y))
                    base.set_at((x, y), (*(min(255, round(own + part * level / 127.5)) for own, part in zip((r, g, b), skin)), a))
        tint.fill((255, 255, 0, 255), special_flags=pygame.BLEND_RGBA_MULT)
        art = Art(base, tint)
    if pose.mirrored:
        art = art.each(lambda half: pygame.transform.flip(half, True, False))
    return art.each(lambda half: half.subsurface(WINDOW).copy())


# -- the files --------------------------------------------------------------------------------


def save(art: Art, name: str, output: Path) -> None:
    pygame.image.save(art.base, output / f"{name}.png")
    if art.tint.get_bounding_rect().width and any(pygame.image.tobytes(art.tint, "RGB")):
        plain = pygame.Surface(art.tint.get_size(), 0, 24)
        plain.blit(pygame.image.frombuffer(pygame.image.tobytes(art.tint, "RGB"), plain.get_size(), "RGB"), (0, 0))
        pygame.image.save(plain, output / f"{name}_tint.png")


def build_body(key: str, output: Path = OUTPUT) -> None:
    pose = POSES[key]
    save(finish(body_art(pose.body)[0], pose), key, output)


def build_look(key: str, name: str, output: Path = OUTPUT) -> None:
    """One head's, or one helmet's, picture for one pose."""
    save(dress(name, key), f"{key}-{name}", output)


def build_shape(key: str, output: Path = OUTPUT) -> None:
    """Everything a player in this pose may cover, whatever is on his shoulders: only its alpha
    counts. The game lays its cards out around it. The other pictures must be there."""
    shape = pygame.image.load(output / f"{key}.png")
    for name in (*POSES[key].heads, *TIERS):
        shape.blit(pygame.image.load(output / f"{key}-{name}.png"), (0, 0))
    shape.fill((255, 255, 255, 0), special_flags=pygame.BLEND_RGBA_MAX)
    pygame.image.save(shape, output / f"{key}-shape.png")


FACE = ((272, 313), (750, 313), (750, 886), (272, 886))  # crown to chin, ear to nose, on a head's picture


def face_place(key: str) -> tuple[int, int, int, int]:
    """Where a face is on the finished picture (``_FACES`` in ``player_art.py``)."""
    pose = POSES[key]
    face, _neck, foot = _head_pieces("plain", pose)
    side = pygame.Vector2(GRID * DOT * HEAD_SCALE / 2)
    corners = [((pygame.Vector2(x, y) + pygame.Vector2(MARGIN * DOT)) * HEAD_SCALE - side).rotate(pose.tilt)
               for x, y in FACE]
    middle = _corner(pose, foot)
    xs = [middle.x + (-corner.x if pose.left else corner.x) for corner in corners]
    ys = [middle.y + corner.y for corner in corners]
    if pose.mirrored:
        xs = [SIZE[0] - x for x in xs]
    left, top = round(min(xs)) - WINDOW.left, round(min(ys)) - WINDOW.top
    return left, top, round(max(xs)) - WINDOW.left - left, round(max(ys)) - WINDOW.top - top


def build_pose(key: str) -> tuple[str, tuple[int, int, int, int]]:
    build_body(key)
    for name in (*POSES[key].heads, *TIERS):
        build_look(key, name)
    build_shape(key)
    return key, face_place(key)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--pose", choices=tuple(POSES))
    options = parser.parse_args()
    OUTPUT.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor() as pool:
        for done, face in pool.map(build_pose, (options.pose,) if options.pose else tuple(POSES)):
            print(f"{done}: face {face}")
