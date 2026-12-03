"""Render assets/readme-cat.gif: a dot-matrix cat playing with a ball.

Each body part is a smooth outline that gets sampled once into a halftone
cloud of dots and short dashes. Dot size follows a fake light: bright along the
upper-left rim, darker deep inside the shape and on the shadow side. Every
frame moves the clouds with their part's transform, so the head, ears, paw,
tail and ball really move instead of the whole image sliding.

    python scripts/cat_gif.py [output.gif]

Needs Pillow.
"""

import math
import random
import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter

W, H = 900, 400
FRAMES = 36
FPS = 12
GROUND = 360
PITCH = 4            # grid pitch of the dot matrix
SEED = 11

BLACK, GRAY, WHITE = 0, 1, 2
PALETTE = [0, 0, 0, 96, 96, 96, 255, 255, 255]
LIGHT = (-0.55, -0.85)   # light comes from the upper left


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


def ellipse(cx, cy, rx, ry, n=40):
    return [(cx + rx * math.cos(a), cy + ry * math.sin(a))
            for a in (2 * math.pi * i / n for i in range(n))]


def lerp(a, b, f):
    return a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f


def transform(pts, pivot, angle, offset=(0.0, 0.0)):
    """Rotate around pivot (degrees, clockwise on screen), then shift."""
    c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    px, py = pivot
    ox, oy = offset
    return [(px + (x - px) * c - (y - py) * s + ox,
             py + (x - px) * s + (y - py) * c + oy) for x, y in pts]


def smooth(a):
    return a * a * (3 - 2 * a)


def keyed(t, keys):
    """Ease between (time, value) keys that start at 0 and end at 1."""
    for (t0, v0), (t1, v1) in zip(keys, keys[1:]):
        if t0 <= t <= t1:
            return v0 + (v1 - v0) * smooth((t - t0) / (t1 - t0))
    return keys[-1][1]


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
    """Brightness to a mark: long white dash down to a single gray pixel.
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
    values below 1 thin the marks out. pattern(x, y) scales brightness (stripes).
    lines: (points, kind) strokes added on top, such as fur contours.
    """

    def __init__(self, shapes, rng, pattern=None, glow=1.0, lines=()):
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
                side = max(0.0, min(1.0, 0.5 + 0.6 * (nx * LIGHT[0] + ny * LIGHT[1])))
                rim = math.exp(-(dep - 1) / 2.2)
                b = 0.2 + 0.52 * side + glow * 0.5 * rim * (0.35 + 0.65 * side)
                if pattern:
                    b *= pattern(x, y)
                b += rng.uniform(-0.07, 0.07)
                if dep <= 1:
                    kind = "dot" if side > 0.35 else "pix"
                else:
                    kind = kind_for(b, rng.random())
                if kind:
                    self.points.append((x, y, kind))

        for line, kind in lines:
            for x, y in line[::2]:
                self.points.append((x, y, kind))

    def polys(self):
        return [poly for poly, dens in self.shapes if dens > 0]


def stamp(d, x, y, kind):
    x, y = int(round(x)), int(round(y))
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


def tabby(x, y):
    """Soft stripes across the back and haunch, fading out towards the chest."""
    band = 0.5 + 0.5 * math.sin((x * 0.55 - y * 0.85) / 7.5)
    fade = max(0.0, min(1.0, (470 - x) / 120)) * max(0.0, min(1.0, (330 - y) / 90))
    return 1 - 0.38 * band * fade


BODY_OUTLINE = spline([
    (300, 360), (262, 352), (246, 322), (250, 284), (268, 252), (292, 224),
    (322, 198), (356, 176), (392, 162), (432, 166), (462, 186), (480, 214),
    (490, 248), (492, 284), (494, 322), (498, 344), (512, 352), (510, 360),
])
THIGH = spline([(268, 262), (300, 246), (340, 258), (372, 292), (392, 336), (398, 356)],
               closed=False)
CHEST_FUR = spline([(470, 212), (474, 236), (470, 258), (476, 280)], closed=False)
BODY = Part([(BODY_OUTLINE, 1), (ellipse(414, 352, 34, 8), 1)], rng, pattern=tabby,
            lines=[(THIGH, "dot"), (CHEST_FUR, "gdash")])

# Strike leg in local coordinates: shoulder at the origin, leg along +y.
# Built at full reach and squashed along y for shorter poses.
LEG_MAX = 136
LEG = Part([
    (spline([(-16, -6), (-12, 40), (-10, 90), (-11, LEG_MAX - 10), (12, LEG_MAX - 10),
             (11, 90), (13, 40), (16, -6), (0, -14)]), 1),
    (ellipse(4, LEG_MAX - 2, 17, 10), 1),
    (ellipse(-4, LEG_MAX + 5, 1.6, 3.2), 0),
    (ellipse(5, LEG_MAX + 6, 1.6, 3.2), 0),
    (ellipse(13, LEG_MAX + 4, 1.6, 3.2), 0),
], rng, glow=1.2)
SHOULDER = (462, 248)

HEAD_PIVOT = (440, 196)
HEAD_OUTLINE = spline([
    (418, 160), (424, 128), (446, 108), (480, 100), (516, 108), (538, 126),
    (550, 146), (559, 160), (556, 172), (542, 184), (518, 194), (488, 198),
    (456, 194), (432, 184),
])
NEAR_EYE = spline([(476, 140), (486, 131), (500, 130), (508, 138), (498, 146), (484, 146)])
FAR_EYE = spline([(526, 138), (533, 132), (542, 134), (544, 140), (536, 145), (528, 144)])
NOSE = [(x, y) for y in range(155, 163, 2) for x in range(549 + (y - 155) // 2, 559 - (y - 155), 2)]
MOUTH = spline([(554, 166), (552, 174), (544, 178)], closed=False, steps=6)
BROW = spline([(470, 112), (482, 120), (494, 114), (506, 121), (518, 114)],
              closed=False, steps=6)
HEAD = Part([(HEAD_OUTLINE, 1), (NEAR_EYE, 0), (FAR_EYE, 0)], rng,
            lines=[(MOUTH, "gdash"), (BROW, "gdash"), (NOSE + NOSE, "dot")])
EYES = [(NEAR_EYE, (492, 138), 1.0), (FAR_EYE, (535, 139), 0.75)]


def ear(base0, base1, tip, inner):
    outline = spline([base0, ((base0[0] + tip[0]) / 2 - 3, (base0[1] + tip[1]) / 2),
                      tip, ((base1[0] + tip[0]) / 2 + 3, (base1[1] + tip[1]) / 2), base1],
                     steps=6)
    hollow = [lerp(base0, base1, 0.25), lerp(base0, base1, 0.8), lerp(base1, tip, inner)]
    tuft = [lerp(lerp(base0, base1, 0.5), tip, f) for f in (0.15, 0.3, 0.45)]
    return Part([(outline, 1), (hollow, 0.3)], rng, glow=1.3, lines=[(tuft, "gdash")])


EAR_FAR = ear((424, 132), (458, 108), (430, 62), 0.65)
EAR_FAR_PIVOT = (441, 120)
EAR_NEAR = ear((486, 102), (526, 116), (522, 52), 0.62)
EAR_NEAR_PIVOT = (506, 109)

WHISKERS = []
for (x0, y0), (x1, y1) in [((548, 170), (626, 156)), ((550, 175), (632, 178)),
                           ((546, 180), (620, 198)), ((438, 176), (392, 166)),
                           ((440, 182), (396, 188))]:
    n = int(math.dist((x0, y0), (x1, y1)) / 5)
    for i in range(2, n + 1):
        f = i / n
        WHISKERS.append((x0 + (x1 - x0) * f, y0 + (y1 - y0) * f + 3 * f * f,
                         "gdash" if f > 0.4 else "pix"))

BALL_R = 20
BALL_REST = 625
BALL_DOTS = []
for gy in range(-BALL_R, BALL_R + 1, 3):
    for gx in range(-BALL_R, BALL_R + 1, 3):
        x = gx + (gy // 3) % 2 * 1.5
        if x * x + gy * gy <= BALL_R * BALL_R:
            BALL_DOTS.append((x, gy, rng.random()))

FLOOR = []
for x in range(90, 860, 6):
    fade = 1 - abs(x - 470) / 400
    if rng.random() < 0.25 + 0.6 * fade:
        FLOOR.append((x + rng.uniform(-1, 1), GROUND + 1 + rng.choice((0, 0, 0, 4, 9)),
                      "gdash" if rng.random() < fade else "dim"))
SHADOW = [(x, GROUND + rng.choice((-1, 0, 1)), "dim")
          for x in range(250, 520, 3) if rng.random() < 0.7]

TAIL = []
for i in range(110):
    s = i / 109
    width = 13 - 7 * s ** 1.4
    for o in range(-int(width), int(width) + 1, 3):
        TAIL.append((s, o + rng.uniform(-0.5, 0.5), width, rng.random()))


# --- motion -----------------------------------------------------------------

def ball_state(t):
    x = keyed(t, [(0, BALL_REST), (0.16, BALL_REST + 4), (0.34, BALL_REST - 18),
                  (0.44, BALL_REST - 22), (0.62, 812), (0.72, 800),
                  (0.89, BALL_REST + 10), (1, BALL_REST)])
    h = 0.0
    if 0.44 <= t < 0.57:
        s = (t - 0.44) / 0.13
        h = 80 * 4 * s * (1 - s)
    elif 0.57 <= t < 0.65:
        s = (t - 0.57) / 0.08
        h = 22 * 4 * s * (1 - s)
    x += 2.5 * math.sin(2 * math.pi * t * 3) * (1 - bump(t, 0.6, 0.25))
    return x, GROUND - BALL_R - h


def pose(t):
    bx, by = ball_state(t)
    lean = keyed(t, [(0, 0), (0.33, -3), (0.44, 12), (0.56, 4), (0.78, 2),
                     (0.87, 14), (0.95, 3), (1, 0)])
    leg_angle = keyed(t, [(0, 0), (0.33, 0), (0.38, -16), (0.44, 56), (0.5, 50),
                          (0.63, 4), (0.79, 6), (0.87, 50), (0.93, 18), (1, 0)])
    leg_len = keyed(t, [(0, 100), (0.33, 100), (0.38, 82), (0.44, 136), (0.5, 128),
                        (0.63, 100), (0.79, 98), (0.87, 132), (0.93, 108), (1, 100)])
    look = math.degrees(math.atan2(by - 140, bx - (500 + lean)))
    head = max(-18, min(14, 0.45 * (look - 50))) + 2.5 * math.sin(4 * math.pi * t)
    ears = (12 * bump(t, 0.24, 0.035) - 12 * bump(t, 0.45, 0.05) + 8 * bump(t, 0.7, 0.03),
            12 * bump(t, 0.27, 0.035) - 12 * bump(t, 0.46, 0.05) + 8 * bump(t, 0.73, 0.03))
    tail = math.sin(2 * math.pi * t) + 0.6 * bump(t, 0.46, 0.06)
    return dict(ball=(bx, by), lean=lean, leg_angle=leg_angle, leg_len=leg_len,
                head=head, look=look, ears=ears, tail=tail)


# --- drawing ----------------------------------------------------------------

def draw_tail(d, sway):
    """A question-mark tail lying behind the cat; mostly the tip moves."""
    curve = spline([(272, 352), (214, 356), (166, 344), (140, 312),
                    (142 + 10 * sway, 274), (164 + 22 * sway, 250 - 4 * abs(sway))],
                   closed=False, steps=12)
    n = len(curve) - 1
    for s, o, width, r in TAIL:
        i = min(n - 1, int(s * n))
        (x0, y0), (x1, y1) = curve[i], curve[i + 1]
        nx, ny = -(y1 - y0), x1 - x0
        k = math.hypot(nx, ny) or 1
        x, y = x0 + nx / k * o, y0 + ny / k * o
        lit = 0.5 - 0.5 * (o / width) * (1 if ny < 0 else -1)
        stripe = 0.55 + 0.45 * math.cos(s * 34)
        if abs(o) > width - 3:
            stamp(d, x, y, "dot" if lit > 0.4 else "pix")
        else:
            stamp(d, x, y, kind_for(lit * stripe + 0.15 + 0.2 * r, r))


def draw_eyes(d, head_move, look):
    """Bright rim, lit iris and a black slit pupil that follows the ball."""
    look = math.radians(look)
    for outline, centre, size in EYES:
        poly = transform(outline, *head_move)
        (cx, cy), = transform([centre], *head_move)
        px = cx + 3.5 * size * math.cos(look)
        mask = Image.new("1", (W, H), 0)
        ImageDraw.Draw(mask).polygon(poly, fill=1)
        x0, y0 = int(min(x for x, _ in poly)), int(min(y for _, y in poly))
        x1, y1 = int(max(x for x, _ in poly)), int(max(y for _, y in poly))
        for x, y in poly[::2]:
            stamp(d, x, y, "pix")
        for y in range(y0 + 1, y1, 2):
            for x in range(x0 + 1, x1, 2):
                if not mask.getpixel((x, y)) or abs(x - px) < 2.5 * size:
                    continue
                stamp(d, x, y, "pix" if y < cy - 1 and abs(x - px) < 7 * size else "dim")
        stamp(d, px + 3 * size, cy - 3 * size, "dot")


def draw_ball(d, bx, by):
    """Lit sphere with yarn bands that roll with it."""
    spin = -(bx - BALL_REST) / BALL_R
    c, s = math.cos(spin), math.sin(spin)
    d.ellipse((bx - BALL_R - 2, by - BALL_R - 2, bx + BALL_R + 2, by + BALL_R + 2), fill=BLACK)
    for x, y, r in BALL_DOTS:
        dist = math.hypot(x, y) / BALL_R
        z = math.sqrt(max(0.0, 1 - dist * dist))
        lam = max(0.0, -0.5 * x / BALL_R - 0.6 * y / BALL_R + 0.62 * z)
        band = 0.55 + 0.45 * math.cos((x * c - y * s) * 0.42)
        if dist > 0.9:
            kind = "dot" if lam > 0.15 else "dim"
        else:
            kind = kind_for(0.15 + 0.85 * lam * band, r)
        if kind:
            stamp(d, bx + x, by + y, kind)


def render(t):
    img = Image.new("P", (W, H), BLACK)
    img.putpalette(PALETTE)
    d = ImageDraw.Draw(img)
    p = pose(t)
    bx, by = p["ball"]
    lift = GROUND - BALL_R - by

    for x, y, k in FLOOR + SHADOW:
        stamp(d, x, y, k)
    half = int(BALL_R - lift * 0.15)
    for i in range(-half, half + 1, 3):
        stamp(d, bx + i, GROUND + 1, "pix" if lift < 6 else "dim")

    draw_tail(d, p["tail"])
    draw_part(d, BODY)

    head_move = (HEAD_PIVOT, p["head"], (p["lean"], 0))
    draw_part(d, EAR_FAR, (EAR_FAR_PIVOT, -p["ears"][0]), head_move)
    draw_part(d, EAR_NEAR, (EAR_NEAR_PIVOT, p["ears"][1]), head_move)
    draw_part(d, HEAD, head_move)
    draw_eyes(d, head_move, p["look"])
    whisk = transform([(x, y) for x, y, _ in WHISKERS], *head_move)
    for (x, y), (_, _, k) in zip(whisk, WHISKERS):
        stamp(d, x, y, k)

    reach = p["leg_len"]

    def squash(pts):
        return [(x, y * reach / LEG_MAX if y < LEG_MAX - 16 else y - (LEG_MAX - reach))
                for x, y in pts]

    shoulder = (SHOULDER[0] + p["lean"], SHOULDER[1])
    draw_part(d, LEG, ((0, 0), -p["leg_angle"], shoulder), warp=squash)
    draw_ball(d, bx, by)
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
