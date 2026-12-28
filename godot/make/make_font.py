"""Draws the game's own block font (letters made of straight strokes with cut corners, like
jersey numbers) and writes it as three TrueType weights. Standard library only.

    python3 godot/make/make_font.py
"""
import math
import struct
from pathlib import Path

CAP, OUT = 700, Path(__file__).parent.parent / "art" / "fonts"
# name: (stroke, width, how far it is stretched sideways, sharp spurs on its stems)
WEIGHTS = {"Block-Medium": (104, 400, 1, False), "Block-Bold": (132, 424, 1, False), "Block-Heavy": (168, 470, 1, False),
           "Wide-Heavy": (150, 432, 1.34, False), "Wide-Spur": (150, 432, 1.3, True)}
LEFT_STEMS = set("BDEFHKLMNPRIU")  # letters with a straight left side: a spur at its top, and at its foot
SPUR = 74


def glyphs(w, W):
    """name -> (width, strokes). A stroke is centre-line points; ``None`` last means closed."""
    h = w / 2
    b, t, m = h, CAP - h, 350
    c = 60 + w * .22

    def box(W):
        return h, W - h

    l, r = box(W)
    cx = (l + r) / 2
    g = {}
    ring = lambda l, r, b, t, c=c: [(l+c, t), (r-c, t), (r, t-c), (r, b+c), (r-c, b), (l+c, b), (l, b+c), (l, t-c), None]
    s = c * .8
    g["A"] = W, [[(l, b), (l, t-c), (l+c, t), (r-c, t), (r, t-c), (r, b)], [(l, 270), (r, 270)]]
    g["B"] = W, [[(l, t), (r-s, t), (r, t-s), (r, m+s), (r-s, m), (r, m-s), (r, b+s), (r-s, b), (l, b), None], [(l, m), (r-s, m)]]
    g["C"] = W, [[(r, t-c-60), (r, t-c), (r-c, t), (l+c, t), (l, t-c), (l, b+c), (l+c, b), (r-c, b), (r, b+c), (r, b+c+60)]]
    g["D"] = W, [[(l, t), (r-c, t), (r, t-c), (r, b+c), (r-c, b), (l, b), None]]
    e = W - 40
    g["E"] = e, [[(e-h, t), (l, t), (l, b), (e-h, b)], [(l, m), (e-h-50, m)]]
    g["F"] = e, [[(e-h, t), (l, t), (l, b)], [(l, m-10), (e-h-50, m-10)]]
    g["G"] = W, [[(r-10, t), (l+c, t), (l, t-c), (l, b+c), (l+c, b), (r-c, b), (r, b+c), (r, 320), (cx+h, 320)]]
    g["H"] = W, [[(l, b), (l, t)], [(r, b), (r, t)], [(l, m), (r, m)]]
    g["I"] = w, [[(h, b), (h, t)]]
    g["J"] = W-30, [[(r-30, t), (r-30, b+c), (r-30-c, b), (l+c, b), (l, b+c), (l, b+c+60)]]
    g["K"] = W+10, [[(l, b), (l, t)], [(r+10, t), (l+40, m), (r+10, b)]]
    g["L"] = e-10, [[(l, t), (l, b), (e-10-h, b)]]
    M = W + w + 20
    g["M"] = M, [[(h, b), (h, t), (M/2, 270), (M-h, t), (M-h, b)]]
    g["N"] = W+20, [[(l, b), (l, t), (r+20, b), (r+20, t)]]
    g["O"] = W, [ring(l, r, b, t)]
    g["P"] = W, [[(l, b), (l, t), (r-c, t), (r, t-c), (r, 300+c), (r-c, 300), (l, 300)]]
    g["Q"] = W, [ring(l, r, b, t), [(cx+10, 190), (r+20, b-30)]]
    g["R"] = W, [[(l, b), (l, t), (r-c, t), (r, t-c), (r, 310+c), (r-c, 310), (l, 310)], [(cx-10, 310), (r, b)]]
    g["S"] = W, [[(r-10, t), (l+c, t), (l, t-c), (l, m+c*.8), (l+c, m), (r-c, m), (r, m-c*.8), (r, b+c),
                  (r-c, b), (l+10, b)]]
    g["T"] = W, [[(l, t), (r, t)], [(cx, b), (cx, t)]]
    g["U"] = W, [[(l, t), (l, b+c), (l+c, b), (r-c, b), (r, b+c), (r, t)]]
    g["V"] = W+30, [[(l, t+90), (l, t), (cx+15, b), (r+30, t), (r+30, t+90)]]
    V = W + w + 90
    g["W"] = V, [[(h, t), (h+45, b), (V/2, 470), (V-h-45, b), (V-h, t)]]
    g["X"] = W+30, [[(l, t), (r+30, b)], [(l, b), (r+30, t)]]
    g["Y"] = W+30, [[(l, t), (cx+15, 310), (r+30, t)], [(cx+15, b), (cx+15, 310)]]
    g["Z"] = W, [[(l, t), (r, t), (l, b), (r, b)]]
    g["0"] = W, [ring(l, r, b, t)]
    o = w + 90
    g["1"] = o, [[(o-h, b), (o-h, t), (h-20, t-75)]]
    g["2"] = W, [[(l+10, t), (r-c, t), (r, t-c), (r, m+50), (l, b+40), (l, b), (r, b)]]
    g["3"] = W, [[(l, t), (r-c, t), (r, t-c), (r, m+s), (r-s, m), (r, m-s), (r, b+c), (r-c, b), (l, b)], [(cx-20, m), (r-s, m)]]
    g["4"] = W+20, [[(r-45, b), (r-45, t), (l, 215), (r+20, 215)]]
    g["5"] = W, [[(r-10, t), (l, t), (l, 400), (r-c, 400), (r, 400-c), (r, b+c), (r-c, b), (l+10, b)]]
    g["6"] = W, [[(r-10, t), (l+c, t), (l, t-c), (l, b+c), (l+c, b), (r-c, b), (r, b+c), (r, 390-c), (r-c, 390), (l, 390)]]
    g["7"] = W-10, [[(l, t), (r-10, t), (r-10, t-70), (l+90, b)]]
    g["8"] = W, [ring(l, r, m, t, s), ring(l, r, b, m, s)]
    g["9"] = W, [[(l+10, b), (r-c, b), (r, b+c), (r, t-c), (r-c, t), (l+c, t), (l, t-c), (l, 310+c), (l+c, 310), (r, 310)]]
    d = w * .56
    g["-"] = 270, [[(h, 330), (270-h, 330)]]
    g["\u2013"] = 330, [[(h, m), (330-h, m)]]
    g["+"] = 360, [[(h, m), (360-h, m)], [(180, m-180+h), (180, m+180-h)]]
    g["."] = w, [[(h, h-1), (h, h+1)]]
    g[","] = w, [[(h, h), (h-10, h-60)]]
    g[":"] = w, [[(h, 170), (h, 171)], [(h, 500), (h, 501)]]
    g["!"] = w, [[(h, h-1), (h, h+1)], [(h, 290), (h, t)]]
    g["?"] = W-20, [[(l, t-c-20), (l, t-c), (l+c, t), (r-20-c, t), (r-20, t-c), (r-20, 420), (cx, 330), (cx, 290)], [(cx, h-1), (cx, h+1)]]
    g["'"] = w*.8, [[(h*.8, 560), (h*.8, t)]]
    g["/"] = W-60, [[(h-20, b-20), (W-60-h+20, t+20)]]
    g["("] = 250, [[(250-h, t), (h, t-150), (h, b+150), (250-h, b)]]
    g[")"] = 250, [[(h, t), (250-h, t-150), (250-h, b+150), (h, b)]]
    g["&"] = W+60, [[(r+60, b), (l+30, t-130), (l+30, t-60), (l+90, t), (r-110, t), (r-60, t-60), (r-60, t-130), (l, 230), (l, b+c), (l+c, b),
                     (r-60, b), (r+60, 260)]]
    q, z = 230 + w * .3, w * .62
    P = 2 * q + 90
    k = z / 2
    small = lambda x, y: ("thin", [(x+k+45, y+290-k), (x+q-k-45, y+290-k), (x+q-k, y+245-k), (x+q-k, y+45+k), (x+q-k-45, y+k), (x+k+45, y+k),
                                   (x+k, y+45+k), (x+k, y+245-k), None])
    g["%"] = P, [small(0, 410), small(P-q, 0), ("thin", [(P*.26, k), (P*.74, CAP-k)])]
    return g


def clip(poly, W):
    for axis, limit, keep_low in ((0, 0, False), (0, W, True), (1, -70, False), (1, CAP, True)):
        out = []
        for i, p in enumerate(poly):
            q = poly[i - 1]
            inside = lambda v: v[axis] <= limit if keep_low else v[axis] >= limit
            if inside(p) != inside(q):
                f = (limit - q[axis]) / (p[axis] - q[axis])
                out.append((q[0] + f * (p[0] - q[0]), q[1] + f * (p[1] - q[1])))
            if inside(p):
                out.append(p)
        poly = out
        if not poly:
            return []
    return poly


def outline(stroke, w):
    if stroke[0] == "thin":
        stroke, w = stroke[1], w * .62
    closed = stroke[-1] is None
    pts = stroke[:-1] if closed else stroke
    h, polys = w / 2, []
    pairs = list(zip(pts, pts[1:] + pts[:1])) if closed else list(zip(pts, pts[1:]))
    for i, ((x1, y1), (x2, y2)) in enumerate(pairs):
        n = math.hypot(x2 - x1, y2 - y1)
        ux, uy = (x2 - x1) / n * h, (y2 - y1) / n * h
        if not closed and i == 0:
            x1, y1 = x1 - ux, y1 - uy
        if not closed and i == len(pairs) - 1:
            x2, y2 = x2 + ux, y2 + uy
        polys.append([(x1 - uy, y1 + ux), (x2 - uy, y2 + ux), (x2 + uy, y2 - ux), (x1 + uy, y1 - ux)])
    for x, y in pts if closed else pts[1:-1]:
        k = h / math.cos(math.pi / 8)
        polys.append([(x + k * math.cos(math.pi / 8 + a * math.pi / 4), y + k * math.sin(math.pi / 8 + a * math.pi / 4)) for a in range(8)])
    return polys


def clockwise(poly):
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(poly, poly[1:] + poly[:1]))
    return poly if area < 0 else poly[::-1]


def glyf(polys):
    polys = [[(round(x), round(y)) for x, y in clockwise(p)] for p in polys if p]
    if not polys:
        return b"", (0, 0, 0, 0)
    flat = [p for poly in polys for p in poly]
    xs, ys = [p[0] for p in flat], [p[1] for p in flat]
    data = struct.pack(">hhhhh", len(polys), min(xs), min(ys), max(xs), max(ys))
    end = -1
    for poly in polys:
        end += len(poly)
        data += struct.pack(">H", end)
    data += struct.pack(">H", 0) + bytes([0x41] + [1] * (len(flat) - 1))  # 0x40: contours overlap
    for values in (xs, ys):
        data += b"".join(struct.pack(">h", v - p) for v, p in zip(values, [0] + values))
    return data + b"\0" * (-len(data) % 4), (min(xs), min(ys), max(xs), max(ys))


def spurs(ch, width):
    """Sharp points where a stem meets the line, like cleats."""
    top, foot = CAP, 0
    left = lambda y, way: [(-SPUR, y), (30, y), (30, y - way * 150)]
    right = lambda y, way: [(width + SPUR, y), (width - 30, y), (width - 30, y - way * 150)]
    points = []
    if ch in LEFT_STEMS:
        points.append(left(top, 1))
        if ch != "U":
            points.append(left(foot, -1))
    if ch in "TZ7":
        points.append(left(top, 1))
    if ch in "HMNKRXA":
        points.append(right(foot, -1))
    if ch in "TEFZ":
        points.append(right(top, 1))
    if ch in "LEZ2":
        points.append(right(foot, -1))
    if ch == "U":
        points.append(right(top, 1))
    return points


def write(name, w, W, stretch, spur):
    side = 34
    chars = glyphs(w, W)
    entries = [(None, 300, b"")]
    for ch, (width, strokes) in sorted(chars.items()):
        polys = [clip(p, width) for s in strokes for p in outline(s, w)]
        polys = [[(x * stretch, y) for x, y in p] for p in polys]
        width *= stretch
        if spur and spurs(ch, width):
            polys = [[(x + SPUR * 0.6, y) for x, y in p] for p in polys + spurs(ch, width)]
            width += SPUR * 1.2
        entries.append((ch, width, polys))
    order = {ch: i for i, (ch, *_rest) in enumerate(entries)}
    data, loca, hmtx, boxes = b"", [0], b"", []
    for ch, width, polys in entries:
        polys = [[(x + side, y) for x, y in p] for p in polys]
        one, bounds = glyf(polys)
        data += one
        loca.append(len(data))
        boxes.append(bounds)
        hmtx += struct.pack(">Hh", round(width + 2 * side), bounds[0])
    entries.append((" ", 0, b""))
    hmtx += struct.pack(">Hh", 230, 0)
    loca.append(len(data))
    order[" "] = len(entries) - 1
    count = len(entries)
    codes = {ord(ch): i for ch, i in order.items() if ch}
    codes.update({ord(ch.lower()): i for ch, i in order.items() if ch and ch.isalpha()})
    segments = [(c, c, (codes[c] - c) & 0xFFFF) for c in sorted(codes)] + [(0xFFFF, 0xFFFF, 1)]
    n = len(segments)
    log = int(math.log2(n))
    sub = struct.pack(">HHHHHHH", 4, 16 + 8 * n, 0, 2 * n, 2 ** (log + 1), log, 2 * n - 2 ** (log + 1))
    sub += b"".join(struct.pack(">H", s[1]) for s in segments) + b"\0\0" + b"".join(struct.pack(">H", s[0]) for s in segments)
    sub += b"".join(struct.pack(">H", s[2]) for s in segments) + b"\0\0" * n
    cmap = struct.pack(">HHHHI", 0, 1, 3, 1, 12) + sub
    box = (min(x[0] for x in boxes), min(x[1] for x in boxes), max(x[2] for x in boxes), max(x[3] for x in boxes))
    up, down = 860, -200
    names = {1: "Draft Drive " + name, 2: "Regular", 4: "Draft Drive " + name, 6: "DraftDrive" + name}
    text, records = b"", b""
    for key, value in names.items():
        raw = value.encode("utf-16-be")
        records += struct.pack(">HHHHHH", 3, 1, 0x409, key, len(raw), len(text))
        text += raw
    tables = {
        b"head": struct.pack(">IIIIHHqqhhhhHHhhh", 0x10000, 0x10000, 0, 0x5F0F3CF5, 3, 1000, 0, 0, *box, 0, 8, 2, 1, 0),
        b"hhea": struct.pack(">IhhhHhhhhhhhhhhhH", 0x10000, up, down, 0, 800, 0, 0, box[2], 1, 0, 0, 0, 0, 0, 0, 0, count),
        b"maxp": struct.pack(">IHHHHHHHHHHHHHH", 0x10000, count, 400, 60, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0),
        b"hmtx": hmtx, b"loca": b"".join(struct.pack(">I", x) for x in loca), b"glyf": data, b"cmap": cmap,
        b"name": struct.pack(">HHH", 0, len(names), 6 + 12 * len(names)) + records + text,
        b"post": struct.pack(">IIhhIIIII", 0x30000, 0, -100, 50, 0, 0, 0, 0, 0),
        b"OS/2": struct.pack(">HhHHH10hh10sIIII4sHHHhhhHHIIhhHHH", 4, 450, 700, 5, 0, *[0] * 10, 0, b"\0" * 10, 0, 0, 0, 0, b"DDFB", 0x40,
                             32, 0x2013, up, down, 0, up, -down, 1, 0, 500, CAP, 0, 32, 1),
    }
    offset, directory, body = 12 + 16 * len(tables), b"", b""
    for tag in sorted(tables):
        raw = tables[tag]
        padded = raw + b"\0" * (-len(raw) % 4)
        total = sum(struct.unpack(f">{len(padded) // 4}I", padded)) & 0xFFFFFFFF
        directory += struct.pack(">4sIII", tag, total, offset + len(body), len(raw))
        body += padded
    k = int(math.log2(len(tables)))
    font = struct.pack(">IHHHH", 0x10000, len(tables), 16 * 2 ** k, k, 16 * len(tables) - 16 * 2 ** k) + directory + body
    (OUT / f"{name}.ttf").write_bytes(font)


for name, (w, W, stretch, spur) in WEIGHTS.items():
    write(name, w, W, stretch, spur)
