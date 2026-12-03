"""Render assets/readme-cat.gif: a dot-matrix cat sitting and looking around.

Each body part is a smooth outline that gets sampled once into a halftone
cloud of dots and short dashes. Mark size follows a fake light: bright along
the upper-left rim, darker deep inside a shape and on the shadow side. Every
frame moves the clouds with their part's transform, so the head tilts, an ear
twitches, the eyes blink and look around, the tail sways and the body breathes.

    python scripts/cat_gif.py [output.gif]

Needs Pillow.
"""

import math
import random
import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter

W, H = 900, 400
CX = 450             # the cat is symmetric around this x
GROUND = 370
FRAMES = 40
FPS = 12
PITCH = 4            # grid pitch of the dot matrix
SEED = 5

BLACK, GRAY, WHITE, GREEN, DEEP_GREEN = 0, 1, 2, 3, 4
PALETTE = [0, 0, 0, 96, 96, 96, 255, 255, 255, 140, 230, 110, 40, 140, 60]
LIGHT = (-0.45, -0.75)   # light comes from the upper left


# --- geometry ---------------------------------------------------------------

def spline(points, closed=True, steps=10):
    """Catmull-Rom curve through the given points."""
    pts = list(points)
    n = len(pts)
    out = []
    for i in range(n if closed else n - 1):
        p0 = pts[(i - 1) % n] if closed or i > 0 else pts[0]
        p1, p2 = pts[i], pts[(i + 1) % n]
        p3 = pts[(i + 2) % n] if closed or i + 2 < n else pts[-1]
        for k in range(steps):
            t = k / steps
            t2, t3 = t * t, t * t * t
            out.append(tuple(0.5 * (2 * p1[j] + (-p0[j] + p2[j]) * t
                                    + (2 * p0[j] - 5 * p1[j] + 4 * p2[j] - p3[j]) * t2
                                    + (-p0[j] + 3 * p1[j] - 3 * p2[j] + p3[j]) * t3)
                             for j in (0, 1)))
    if not closed:
        out.append(pts[-1])
    return out


def mirror(pts):
    return [(2 * CX - x, y) for x, y in pts]


def symmetric(left_half):
    """Closed outline from its left half, listed top to bottom on the axis."""
    return left_half + mirror(left_half[-2:0:-1])


def ellipse(cx, cy, rx, ry, n=40):
    return [(cx + rx * math.cos(a), cy + ry * math.sin(a))
            for a in (2 * math.pi * i / n for i in range(n))]


def transform(pts, pivot, angle, offset=(0.0, 0.0)):
    """Rotate around pivot (degrees, clockwise on screen), then shift."""
    c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    px, py = pivot
    ox, oy = offset
    return [(px + (x - px) * c - (y - py) * s + ox,
             py + (x - px) * s + (y - py) * c + oy) for x, y in pts]


def bump(t, center, width):
    """Bell curve on the loop, so it wraps cleanly from t=1 back to t=0."""
    d = min(abs(t - center), 1 - abs(t - center)) / width
    return math.exp(-d * d)


# --- halftone ---------------------------------------------------------------

def depth_map(mask, levels=14):
    """Distance of each pixel from the edge, in pixels, capped at `levels`."""
    solid = mask.point(lambda v: 255 if v else 0)
    depth = Image.new("L", mask.size, 0)
    for _ in range(levels):
        depth = ImageChops.add(depth, solid.point(lambda v: 1 if v else 0))
        solid = solid.filter(ImageFilter.MinFilter(3))
    return depth


def kind_for(b, r):
    """Brightness to a mark, from a long white dash down to a gray pixel.
    r is a fixed per-point random number, so marks do not flicker."""
    if b > 0.8:
        return "dash" if r < 0.55 else "dot"
    if b > 0.6:
        return "dot" if r < 0.7 else "dash"
    if b > 0.42:
        return "pix"
    if b > 0.26:
        return "gdash" if r < 0.5 else "dim"
    return "dim" if r < 0.55 else None


class Part:
    """A filled outline turned into halftone marks.

    shapes: (polygon, density) pairs drawn in order; density 0 cuts a hole and
    values below 1 thin the marks out. pattern(x, y) scales brightness.
    lines: (points, kind) strokes added on top, such as fur contours.
    """

    def __init__(self, shapes, rng, pattern=None, glow=1.0, lines=(), outline=True):
        self.shapes = shapes
        xs = [x for poly, _ in shapes for x, _ in poly]
        ys = [y for poly, _ in shapes for _, y in poly]
        x0, y0 = int(min(xs)) - 3, int(min(ys)) - 3
        x1, y1 = int(max(xs)) + 4, int(max(ys)) + 4
        mask = Image.new("L", (x1 - x0, y1 - y0), 0)
        d = ImageDraw.Draw(mask)
        for poly, dens in shapes:
            d.polygon([(x - x0, y - y0) for x, y in poly], fill=int(255 * dens))
        depth = depth_map(mask)
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        hw, hh = (x1 - x0) / 2, (y1 - y0) / 2

        self.points = []
        for gy in range(y0, y1, PITCH):
            shift = (gy // PITCH) % 2 * PITCH / 2
            for gx in range(x0, x1, PITCH):
                x = gx + shift + rng.uniform(-0.6, 0.6)
                y = gy + rng.uniform(-0.4, 0.4)
                mx, my = int(x - x0), int(y - y0)
                if not (0 <= mx < mask.width and 0 <= my < mask.height):
                    continue
                dens = mask.getpixel((mx, my)) / 255
                if dens <= 0 or rng.random() > dens:
                    continue
                dep = depth.getpixel((mx, my))
                nx, ny = (x - cx) / hw, (y - cy) / hh
                side = max(0.0, min(1.0, 0.55 + 0.45 * (nx * LIGHT[0] + ny * LIGHT[1])))
                rim = math.exp(-(dep - 1) / 2.2)
                b = 0.2 + 0.52 * side + glow * 0.5 * rim * (0.35 + 0.65 * side)
                if pattern:
                    b *= pattern(x, y)
                b += rng.uniform(-0.07, 0.07)
                if dep <= 1:
                    continue  # the outline pass below draws the edge
                else:
                    kind = kind_for(b, rng.random())
                if kind:
                    self.points.append((x, y, kind))

        # A continuous rim keeps the silhouette readable on the shadow side too.
        if outline:
            for x, y in self.edge(mask, x0, y0):
                lit = 0.55 + 0.45 * ((x - cx) / hw * LIGHT[0] + (y - cy) / hh * LIGHT[1])
                self.points.append((x, y, "dot" if lit > 0.35 else "pix"))

        for line, kind in lines:
            for x, y in line[::2]:
                self.points.append((x, y, kind))

    @staticmethod
    def edge(mask, x0, y0, step=3):
        """Points along the inside of the mask's border, about `step` apart."""
        solid = mask.point(lambda v: 255 if v else 0)
        border = ImageChops.subtract(solid, solid.filter(ImageFilter.MinFilter(3)))
        taken = set()
        out = []
        for y in range(border.height):
            for x in range(border.width):
                if border.getpixel((x, y)) and (x // step, y // step) not in taken:
                    taken.add((x // step, y // step))
                    out.append((x + x0, y + y0))
        return out

    def polys(self):
        return [poly for poly, dens in self.shapes if dens > 0]


def stamp(d, x, y, kind):
    x, y = int(round(x)), int(round(y))
    if kind == "green":
        d.point((x, y), fill=GREEN)
        return
    if kind == "deep":
        d.point((x, y), fill=DEEP_GREEN)
        return
    if kind == "dot":
        d.rectangle((x, y, x + 1, y + 1), fill=WHITE)
    elif kind == "dash":
        d.rectangle((x - 1, y, x + 2, y), fill=WHITE)
    elif kind == "pix":
        d.point((x, y), fill=WHITE)
    elif kind == "gdash":
        d.rectangle((x - 1, y, x + 2, y), fill=GRAY)
    elif kind == "dim":
        d.point((x, y), fill=GRAY)


def draw_part(d, part, *steps, warp=None):
    """Draw a part moved by (pivot, angle, offset) steps applied in order,
    blacking out its silhouette first so it hides what is behind it."""
    def move(pts):
        if warp:
            pts = warp(pts)
        for step in steps:
            pts = transform(pts, *step)
        return pts

    for poly in part.polys():
        d.polygon(move(poly), fill=BLACK)
    for (x, y), (_, _, kind) in zip(move([(x, y) for x, y, _ in part.points]), part.points):
        stamp(d, x, y, kind)


# --- the cat ----------------------------------------------------------------

rng = random.Random(SEED)


def body_fur(x, y):
    """A bright bib down the chest and soft tabby stripes on the flanks."""
    bib = math.exp(-((x - CX) / 38) ** 2 - ((y - 250) / 45) ** 2)
    side = min(1.0, max(0.0, (abs(x - CX) - 45) / 50))
    stripe = 0.5 + 0.5 * math.sin(y / 6.5 + abs(x - CX) * 0.06)
    return (1 + 0.35 * bib) * (1 - 0.35 * stripe * side)


def head_fur(x, y):
    """Lighter muzzle and chin, a few stripes on the forehead."""
    muzzle = math.exp(-((x - CX) / 34) ** 2 - ((y - 195) / 22) ** 2)
    brow = math.exp(-((x - CX) / 40) ** 2 - ((y - 105) / 20) ** 2)
    stripe = 0.5 + 0.5 * math.cos((x - CX) / 5)
    return (1 + 0.3 * muzzle) * (1 - 0.3 * stripe * brow)


BODY_OUTLINE = symmetric([
    (450, 192), (408, 200), (382, 226), (368, 262), (354, 298), (336, 328),
    (322, 352), (330, 368), (380, 371), (450, 371),
])
LEG_EDGES = [spline([(418, 236), (412, 290), (414, 336), (402, 362)], closed=False),
             spline([(482, 236), (488, 290), (486, 336), (498, 362)], closed=False)]
HAUNCH = spline([(352, 300), (380, 318), (398, 346), (396, 368)], closed=False)
BODY = Part([
    (BODY_OUTLINE, 1),
    (ellipse(362, 336, 46, 34), 1), (ellipse(538, 336, 46, 34), 1),
    (ellipse(424, 364, 26, 9), 1), (ellipse(476, 364, 26, 9), 1),
    ([(415, 358), (417, 358), (417, 372), (415, 372)], 0),
    ([(428, 358), (430, 358), (430, 372), (428, 372)], 0),
    ([(470, 358), (472, 358), (472, 372), (470, 372)], 0),
    ([(483, 358), (485, 358), (485, 372), (483, 372)], 0),
], rng, pattern=body_fur,
    lines=[(LEG_EDGES[0], "gdash"), (LEG_EDGES[1], "gdash"),
           (spline([(450, 272), (450, 362)], closed=False), "dim"),
           (HAUNCH, "dot"), (mirror(HAUNCH), "pix")])

NECK = (450, 214)
HEAD_OUTLINE = symmetric([
    (450, 80), (414, 84), (384, 98), (366, 120), (358, 146), (356, 160),
    (346, 172), (356, 180), (348, 192), (366, 204), (392, 216), (420, 224), (450, 226),
])
NOSE = spline([(440, 180), (450, 178), (460, 180), (453, 189), (447, 189)], steps=6)
MOUTH = [spline([(450, 189), (450, 195), (445, 201), (437, 200)], closed=False, steps=12),
         spline([(450, 195), (455, 201), (463, 200)], closed=False, steps=12)]
BROW = [p for x in (434, 450, 466) for p in spline([(x, 92), (x + (x - CX) * 0.15, 112)],
                                                   closed=False, steps=6)]
HEAD = Part([(HEAD_OUTLINE, 1)], rng, pattern=head_fur, glow=1.1,
            lines=[(BROW, "gdash")])

LEFT_EYE = spline([(392, 151), (399, 138), (413, 132), (428, 137), (434, 149),
                   (426, 160), (411, 164), (398, 160)])
EYES = [(LEFT_EYE, (413, 148)), (mirror(LEFT_EYE), (487, 148))]


def ear(base0, base1, tip):
    mid0 = ((base0[0] + tip[0]) / 2 - 4, (base0[1] + tip[1]) / 2)
    mid1 = ((base1[0] + tip[0]) / 2 + 4, (base1[1] + tip[1]) / 2)
    outline = spline([base0, mid0, tip, mid1, base1], steps=6)
    inner = [(base0[0] + (base1[0] - base0[0]) * 0.25, base0[1] + (base1[1] - base0[1]) * 0.25 - 2),
             (base0[0] + (base1[0] - base0[0]) * 0.8, base0[1] + (base1[1] - base0[1]) * 0.8 - 2),
             (tip[0] + (base1[0] - tip[0]) * 0.3, tip[1] + (base1[1] - tip[1]) * 0.3)]
    tuft = spline([((base0[0] + base1[0]) / 2, (base0[1] + base1[1]) / 2 - 4),
                   ((base0[0] + base1[0] + tip[0]) / 3, (base0[1] + base1[1] + tip[1]) / 3)],
                  closed=False, steps=5)
    pivot = ((base0[0] + base1[0]) / 2, (base0[1] + base1[1]) / 2)
    return Part([(outline, 1), (inner, 0.3)], rng, glow=1.3, lines=[(tuft, "gdash")]), pivot


EAR_L, EAR_L_PIVOT = ear((370, 122), (430, 88), (364, 36))
EAR_R, EAR_R_PIVOT = ear(*mirror([(430, 88), (370, 122), (364, 36)]))

WHISKERS = []
for (x0, y0), (x1, y1) in [((418, 186), (338, 172)), ((418, 191), (334, 192)),
                           ((420, 196), (342, 212))]:
    for a, b in (((x0, y0), (x1, y1)), ((2 * CX - x0, y0), (2 * CX - x1, y1))):
        n = int(math.dist(a, b) / 5)
        for i in range(2, n + 1):
            f = i / n
            WHISKERS.append((a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f + 4 * f * f,
                             "gdash" if f > 0.45 else "pix"))

TAIL = []          # (position along the tail, offset across it, random)
for i in range(150):
    s = i / 149
    for o in range(-18, 19, 3):
        TAIL.append((s, o + rng.uniform(-0.6, 0.6), rng.random()))
# scalloped tufts along both edges instead of a smooth tube
TAIL_FUZZ = [2.6 * abs(math.sin(i * 0.55)) + rng.uniform(-0.8, 0.8) for i in range(150)]
TAIL_HAIRS = [(row, side, rng.uniform(3, 8), rng.uniform(0.2, 0.9))
              for row in range(2, 150, 3) for side in (-1, 1) if rng.random() < 0.8]

FLOOR = []
for x in range(150, 760, 6):
    fade = 1 - abs(x - CX) / 320
    if rng.random() < 0.2 + 0.6 * fade:
        FLOOR.append((x + rng.uniform(-1, 1), GROUND + 2 + rng.choice((0, 0, 0, 4, 9)),
                      "gdash" if rng.random() < fade else "dim"))


# --- motion -----------------------------------------------------------------

def pose(t):
    blink = max(bump(t, 0.28, 0.022), bump(t, 0.36, 0.02))
    return dict(
        breath=0.012 * math.sin(2 * math.pi * t),
        tilt=5 * math.sin(2 * math.pi * t) + 4 * bump(t, 0.7, 0.08),
        look=5 * math.sin(2 * math.pi * (t + 0.15)),
        open=1 - 0.95 * blink,
        ear_l=-10 * bump(t, 0.6, 0.025) + 3 * bump(t, 0.66, 0.03),
        ear_r=14 * bump(t, 0.58, 0.022) - 5 * bump(t, 0.63, 0.03),
        tail=math.sin(2 * math.pi * t) + 0.5 * math.sin(4 * math.pi * t + 1),
    )


# --- drawing ----------------------------------------------------------------

def tail_width(s, i):
    """Thick and even along the length, rounded at the tip, with a ragged fur edge."""
    tip = math.sqrt(max(0.0, 1 - ((s - 0.86) / 0.14) ** 2)) if s > 0.86 else 1.0
    return (14 - 2 * s) * tip + TAIL_FUZZ[i] * tip


def draw_tail(d, sway):
    """A fluffy tail lying on the floor and hooking up at the end; the tip flicks."""
    curve = spline([(548, 360), (600, 366), (648, 360), (680, 336),
                    (690 + 4 * sway, 304), (680 + 14 * sway, 280 - 2 * abs(sway))],
                   closed=False, steps=12)
    n = len(curve) - 1
    rows = len(TAIL_FUZZ)
    edge = []
    for s, o, r in TAIL:
        i = min(n - 1, int(s * n))
        row = min(rows - 1, int(s * rows))
        width = tail_width(s, row)
        if abs(o) > width:
            continue
        (x0, y0), (x1, y1) = curve[i], curve[i + 1]
        nx, ny = -(y1 - y0), x1 - x0
        k = math.hypot(nx, ny) or 1
        nx, ny = nx / k, ny / k
        x, y = x0 + nx * o, y0 + ny * o
        # light from the upper left: the side whose normal points up-left is lit
        lit = 0.55 + 0.45 * (o / max(width, 1)) * (nx * LIGHT[0] + ny * LIGHT[1])
        ring = 0.85 + 0.15 * math.cos(s * 14)
        stamp(d, x, y, kind_for((0.2 + 0.6 * lit) * ring + 0.12 * r, r))
    for row in range(rows):
        s = row / (rows - 1)
        i = min(n - 1, int(s * n))
        (x0, y0), (x1, y1) = curve[i], curve[i + 1]
        nx, ny = -(y1 - y0), x1 - x0
        k = math.hypot(nx, ny) or 1
        width = tail_width(s, row)
        for side in (-1, 1):
            edge.append((x0 + nx / k * width * side, y0 + ny / k * width * side))
    for x, y in edge:
        stamp(d, x, y, "dot")
    # loose hairs leaning towards the tip make it read as fur, not a tube
    for row, side, length, lean in TAIL_HAIRS:
        s = row / (rows - 1)
        i = min(n - 1, int(s * n))
        (x0, y0), (x1, y1) = curve[i], curve[i + 1]
        tx, ty = x1 - x0, y1 - y0
        k = math.hypot(tx, ty) or 1
        tx, ty = tx / k, ty / k
        nx, ny = -ty * side, tx * side
        width = tail_width(s, row)
        hx, hy = nx + tx * lean, ny + ty * lean
        hk = math.hypot(hx, hy)
        if s > 0.9:
            length += 4
        for j in range(int(length)):
            stamp(d, x0 + nx * width + hx / hk * j, y0 + ny * width + hy / hk * j,
                  "pix" if j < length * 0.6 else "dim")


def draw_eyes(d, head_move, look, openness):
    """Lit iris with a black slit pupil that looks around; lids close to a line."""
    for outline, (ex, ey) in EYES:
        lid = [(x, ey + (y - ey) * openness + (1 - openness) * 3) for x, y in outline]
        poly = transform(lid, *head_move)
        (cx, cy), = transform([(ex, ey + (1 - openness) * 3)], *head_move)
        d.polygon(poly, fill=BLACK)
        for x, y in poly:
            stamp(d, x, y, "dot" if y > cy - 2 or openness < 0.3 else "pix")
        if openness < 0.3:
            continue
        mask = Image.new("1", (W, H), 0)
        ImageDraw.Draw(mask).polygon(poly, fill=1)
        px = cx + look
        x0, y0 = int(min(x for x, _ in poly)), int(min(y for _, y in poly))
        x1, y1 = int(max(x for x, _ in poly)), int(max(y for _, y in poly))
        for y in range(y0 + 2, y1 - 1, 2):
            for x in range(x0 + 2, x1 - 1, 2):
                if not mask.getpixel((x, y)) or abs(x - px) < 3.2:
                    continue
                ring = math.hypot((x - px) / 14, (y - cy) / 12)
                stamp(d, x, y, "green" if ring < 0.7 else "deep")
                stamp(d, x + 1, y + 1, "green" if ring < 0.5 else "deep")
        d.ellipse((px + 3, cy - 8, px + 7, cy - 4), fill=WHITE)
        stamp(d, px - 6, cy + 5, "pix")


def draw_face(d, head_move):
    """Solid little nose and a thin mouth line."""
    nose = transform(NOSE, *head_move)
    d.polygon(nose, fill=BLACK)
    mask = Image.new("1", (W, H), 0)
    ImageDraw.Draw(mask).polygon(nose, fill=1)
    x0, y0 = int(min(x for x, _ in nose)), int(min(y for _, y in nose))
    x1, y1 = int(max(x for x, _ in nose)), int(max(y for _, y in nose))
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            if mask.getpixel((x, y)) and (x + y) % 2 == 0:
                stamp(d, x, y, "pix")
    for x, y in nose:
        stamp(d, x, y, "pix")
    for line in MOUTH:
        for x, y in transform(line, *head_move):
            stamp(d, x, y, "pix")


def render(t):
    img = Image.new("P", (W, H), BLACK)
    img.putpalette(PALETTE)
    d = ImageDraw.Draw(img)
    p = pose(t)

    for x, y, k in FLOOR:
        stamp(d, x, y, k)

    draw_tail(d, p["tail"])

    rise = 1 + p["breath"]

    def breathe(pts):
        return [(x, GROUND - (GROUND - y) * rise) for x, y in pts]

    draw_part(d, BODY, warp=breathe)

    head_move = (NECK, p["tilt"], (0, -(GROUND - NECK[1]) * p["breath"]))
    draw_part(d, EAR_L, (EAR_L_PIVOT, p["ear_l"]), head_move)
    draw_part(d, EAR_R, (EAR_R_PIVOT, p["ear_r"]), head_move)
    draw_part(d, HEAD, head_move)
    draw_eyes(d, head_move, p["look"], p["open"])
    draw_face(d, head_move)
    whisk = transform([(x, y) for x, y, _ in WHISKERS], *head_move)
    for (x, y), (_, _, k) in zip(whisk, WHISKERS):
        stamp(d, x, y, k)
    return img


def main():
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else \
        Path(__file__).resolve().parent.parent / "assets" / "readme-cat.gif"
    frames = [render(i / FRAMES) for i in range(FRAMES)]
    out.parent.mkdir(parents=True, exist_ok=True)
    frames[0].save(out, save_all=True, append_images=frames[1:], loop=0,
                   duration=round(1000 / FPS), optimize=True, disposal=1)
    print(f"{out}: {FRAMES} frames, {out.stat().st_size // 1024} KiB")


if __name__ == "__main__":
    main()
