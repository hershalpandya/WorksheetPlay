"""Shared helpers for diagram programs: shapes in the clay look that record their own facts.

A helper either returns a whole Picture (`cakes`, `angle`, `solar_system`, `planet`) or draws onto
one the program made (`clock`, `ruler`, `strip`, `base_ten`, `counters`). Every helper marks the
elements its facts name, so `diagram_measure.py` can measure them.
"""

import hashlib
import math
import random
from collections.abc import Iterable, Iterator, Sequence
from fractions import Fraction
from typing import Any

import drawsvg as dw
from clay import HEIGHT, INK, Clay, DiagramError, Picture, bead, number, shadow

PLANETS = ("mercury", "venus", "earth", "mars", "jupiter", "saturn", "uranus", "neptune")
BODIES = ("sun", *PLANETS)
# Mean radii in km (NASA planetary fact sheet). Only their order is used: drawn sizes are
# hand-picked so small planets stay visible, but must keep the true order of size.
TRUE_RADIUS = {
    "mercury": 2440,
    "venus": 6052,
    "earth": 6371,
    "mars": 3390,
    "jupiter": 69911,
    "saturn": 58232,
    "uranus": 25362,
    "neptune": 24622,
}
# Radius in a 720 px high solar system.
DRAWN_RADIUS = {
    "mercury": 27,
    "venus": 44,
    "earth": 46,
    "mars": 34,
    "jupiter": 116,
    "saturn": 92,
    "uranus": 64,
    "neptune": 61,
}
SATURN_RING = 2.15  # the ring's outer radius, in planet radii
SATURN_TILT = -16

STRAWBERRY = "#f590b0"
VANILLA = "#fff4dc"
CUT = "#9c5a4a"


def whole(value: Any, what: str, low: int, high: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
        raise DiagramError(f"{what}: expected a whole number from {low} to {high}")
    return value


# ---------------------------------------------------------------------------- cakes

CAKE_WIDTH = 720
CAKE_RADIUS = 292
SQUASH = 0.5  # the top seen at a slant: an affine squash, so equal parts keep equal areas
DEPTH = 120
SQUARE_SIDE = 0.8  # half a square's side, in cake radii, so both shapes look the same size
SQUARE_TURN = math.radians(18)  # a square cake turns a little to show two of its sides
SQUARE_EDGE = ((1, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1))
SQUARE_CORNERS = ((1, -1), (1, 1), (-1, 1), (-1, -1))
SIDE_BANDS = (("#f6d27c", 0.0, 0.38), ("#a6dcc3", 0.38, 0.6), ("#f6d27c", 0.6, 1.0))
BEADS = ("#b9a6ee", "#7fd3b4", "#ffd86e", "#ffffff")


def part_outline(shape: str, parts: int, index: int) -> list[tuple[float, float]]:
    """A part of the flat top, in unit coordinates (y down), as the corners of a polygon.
    A round part lists its centre and arc ends; `part_path` draws the arc between them."""
    if shape == "round":
        start = -90 + 360 * index / parts
        corners = [(0.0, 0.0)]
        for step in range(3):
            angle = math.radians(start + 360 / parts * step / 2)
            corners.append((math.cos(angle), math.sin(angle)))
        return corners
    reach = 8 // parts
    return [(0.0, 0.0)] + [
        (float(x), float(y))
        for x, y in (SQUARE_EDGE[(index * reach + step) % 8] for step in range(reach + 1))
    ]


def on_top(shape: str, point: tuple[float, float], cx: float, cy: float) -> tuple[float, float]:
    """Where a point of the flat top lands in the picture. Turning, scaling and squashing are
    affine, so every part keeps its share of the top's area."""
    x, y = point
    if shape == "square":
        turn = SQUARE_TURN
        x, y = (
            SQUARE_SIDE * (x * math.cos(turn) - y * math.sin(turn)),
            SQUARE_SIDE * (x * math.sin(turn) + y * math.cos(turn)),
        )
    return cx + CAKE_RADIUS * x, cy + CAKE_RADIUS * SQUASH * y


def part_path(shape: str, outline: list[tuple[float, float]], cx: float, cy: float) -> str:
    def at(point: tuple[float, float]) -> str:
        x, y = on_top(shape, point, cx, cy)
        return f"{number(x)},{number(y)}"

    if shape == "round":
        # Two arcs of half the part each, so a half cake never needs an ambiguous 180° arc.
        radii = f"{number(CAKE_RADIUS)},{number(CAKE_RADIUS * SQUASH)}"
        centre, first, middle, last = outline
        return f"M{at(centre)} L{at(first)} A{radii} 0 0 1 {at(middle)} A{radii} 0 0 1 {at(last)} Z"
    return "M" + " L".join(at(point) for point in outline) + " Z"


def bead_spots(outline: list[tuple[float, float]], count: int) -> Iterator[tuple[float, float]]:
    """Points well inside a convex part: between its centroid and its corners."""
    cx = sum(x for x, _ in outline) / len(outline)
    cy = sum(y for _, y in outline) / len(outline)
    yield cx, cy
    for x, y in outline[1 : 1 + count - 1]:
        yield cx + 0.55 * (x - cx), cy + 0.55 * (y - cy)


def side_faces(shape: str, cx: float, cy: float, top: float, bottom: float) -> list[str]:
    """The visible sides of the cake, between two depths below the top's rim."""
    r, ry = CAKE_RADIUS, CAKE_RADIUS * SQUASH
    if shape == "round":
        return [
            f"M{number(cx - r)},{number(cy + top)} L{number(cx - r)},{number(cy + bottom)}"
            f" A{number(r)},{number(ry)} 0 0 0 {number(cx + r)},{number(cy + bottom)}"
            f" L{number(cx + r)},{number(cy + top)}"
            f" A{number(r)},{number(ry)} 0 0 1 {number(cx - r)},{number(cy + top)} Z"
        ]
    corners = [on_top(shape, corner, cx, cy) for corner in SQUARE_CORNERS]
    faces = []
    for (x0, y0), (x1, y1) in zip(corners, corners[1:] + corners[:1], strict=True):
        if x1 < x0:  # an edge drawn right to left faces the viewer (corners go clockwise)
            faces.append(
                f"M{number(x0)},{number(y0 + top)} L{number(x1)},{number(y1 + top)}"
                f" L{number(x1)},{number(y1 + bottom)} L{number(x0)},{number(y0 + bottom)} Z"
            )
    return faces


def top_reach(shape: str) -> float:
    """How far the top reaches above its centre, in pixels."""
    if shape == "round":
        return CAKE_RADIUS * SQUASH
    return -min(on_top(shape, corner, 0, 0)[1] for corner in SQUARE_CORNERS)


def cake(drawing: dw.Drawing, clay: Clay, position: int, spec: dict[str, Any], cx: float) -> None:
    shape, parts, shaded = spec["shape"], spec["parts"], spec["highlighted"]
    r, ry = CAKE_RADIUS, CAKE_RADIUS * SQUASH
    above = top_reach(shape)
    plate_rx, plate_ry = r * 1.16, ry * 1.16
    # Centre the whole cake, plate included, in the picture's height.
    cy = (HEIGHT - (above + DEPTH + plate_ry)) / 2 + above
    plate_y = cy + DEPTH
    drawing.append(shadow(cx + 16, plate_y + plate_ry * 0.55, plate_rx * 0.98, plate_ry * 0.5))
    plate = dw.Group(filter=clay(14, seed=11, grain=0.5))
    plate.append(dw.Ellipse(cx, plate_y, plate_rx, plate_ry, fill="#f4f1f6"))
    plate.append(dw.Ellipse(cx, plate_y - 4, plate_rx * 0.86, plate_ry * 0.84, fill="#ebe6ef"))
    drawing.append(plate)
    for colour, start, end in SIDE_BANDS:
        for face in side_faces(shape, cx, cy, start * DEPTH, end * DEPTH):
            band = dw.Group(filter=clay(9, seed=5))
            band.append(dw.Path(face, fill=colour))
            drawing.append(band)
    beads = 0
    for index in range(parts):
        outline = part_outline(shape, parts, index)
        highlighted = index < shaded
        piece = dw.Group(filter=clay(7, seed=9, grain=0.5, relief=0.7))
        piece.append(
            dw.Path(
                part_path(shape, outline, cx, cy),
                fill=STRAWBERRY if highlighted else VANILLA,
                stroke=CUT,
                stroke_width=3,
                stroke_opacity=0.7,
                stroke_linejoin="round",
                data_part=f"cake-{position}",
                data_shaded="1" if highlighted else "0",
            )
        )
        drawing.append(piece)
        if highlighted:
            count = 2 if parts > 8 else 3
            for point in bead_spots(outline, count):
                x, y = on_top(shape, point, cx, cy)
                drawing.append(bead(clay, x, y, 11, BEADS[beads % len(BEADS)]))
                beads += 1
    if shape == "square" and parts == 8:
        # Like the app's cakes: thicker diagonals group the eighths into quarters.
        for first, second in (
            (SQUARE_CORNERS[0], SQUARE_CORNERS[2]),
            (SQUARE_CORNERS[1], SQUARE_CORNERS[3]),
        ):
            (x0, y0), (x1, y1) = on_top(shape, first, cx, cy), on_top(shape, second, cx, cy)
            groove = dw.Group(filter=clay(3, seed=6, grain=0.3))
            groove.append(
                dw.Line(x0, y0, x1, y1, stroke=CUT, stroke_width=6, stroke_linecap="butt")
            )
            drawing.append(groove)


def cakes(*specs: tuple[str, int, int]) -> Picture:
    """One to three same-size cakes side by side, each given as (shape, parts, shaded): a round
    cake has 2 to 12 equal parts, a square one 2, 4 or 8, cut like the app's `cakeDiagrams`.
    Records a `parts` fact for each cake, named cake-1, cake-2…"""
    if not 1 <= len(specs) <= 3:
        raise DiagramError("draw one to three cakes")
    picture = Picture(CAKE_WIDTH * len(specs))
    for index, (shape, parts, shaded) in enumerate(specs, 1):
        if shape == "round":
            whole(parts, f"cake {index}: parts", 2, 12)
        elif shape == "square":
            if parts not in (2, 4, 8) or isinstance(parts, bool):
                raise DiagramError(f"cake {index}: a square cake has 2, 4 or 8 parts")
        else:
            raise DiagramError(f"cake {index}: the shape is round or square")
        whole(shaded, f"cake {index}: shaded parts", 0, parts)
        spec = {"shape": shape, "parts": parts, "highlighted": shaded}
        cake(picture.drawing, picture.clay, index, spec, CAKE_WIDTH * (index - 0.5))
        picture.fact("parts", group=f"cake-{index}", parts=parts, shaded=shaded)
    return picture


# ---------------------------------------------------------------------------- angle

ROD = "#f08a5d"
ROD_WIDTH = 30
ANGLE_WIDTH = 1200  # the widest an angle picture gets


def angle(degrees: int, turn: int = 0, marker: bool = True) -> Picture:
    """Two clay rods from one corner, the second exactly `degrees` anticlockwise of the first,
    which points `turn` degrees anticlockwise from the right. Records an `angle` fact."""
    whole(degrees, "degrees", 1, 179)
    whole(turn, "turn", 0, 359)
    length, mark = 1.0, 0.27
    directions = [math.radians(turn), math.radians(turn + degrees)]
    ends = [(length * math.cos(a), -length * math.sin(a)) for a in directions]
    xs = [0.0] + [x for x, _ in ends]
    ys = [0.0] + [y for _, y in ends]
    pad = 70
    span_x, span_y = max(max(xs) - min(xs), 0.3), max(max(ys) - min(ys), 0.3)
    scale = min((ANGLE_WIDTH - 2 * pad) / span_x, (HEIGHT - 2 * pad) / span_y)
    width = max(HEIGHT, round(scale * span_x + 2 * pad))
    vx = width / 2 - scale * (max(xs) + min(xs)) / 2
    vy = HEIGHT / 2 - scale * (max(ys) + min(ys)) / 2
    picture = Picture(width)
    drawing, clay = picture.drawing, picture.clay
    if marker:
        size = mark * scale
        a, b = ((vx + size * math.cos(d), vy - size * math.sin(d)) for d in directions)
        wedge = dw.Group(filter=clay(size * 0.4, seed=2, grain=0.5))
        if degrees == 90:
            corner = (a[0] + b[0] - vx, a[1] + b[1] - vy)
            square = [(vx, vy), a, corner, b]
            wedge.append(dw.Lines(*[c for p in square for c in p], close=True, fill="#ffe08a"))
        else:
            wedge.append(
                dw.Path(
                    f"M{number(vx)},{number(vy)} L{number(a[0])},{number(a[1])}"
                    f" A{number(size)},{number(size)} 0 0 0 {number(b[0])},{number(b[1])} Z",
                    fill="#ffe08a",
                )
            )
        drawing.append(wedge)
    for index, (x, y) in enumerate(ends, 1):
        drawing.append(
            dw.Line(
                vx + 8,
                vy + 12,
                vx + scale * x + 8,
                vy + scale * y + 12,
                stroke="#4a3a5a",
                stroke_opacity=0.18,
                stroke_width=ROD_WIDTH,
                stroke_linecap="round",
                filter="url(#shadow)",
            )
        )
        rod = dw.Group(filter=clay(ROD_WIDTH, seed=4 + index))
        rod.append(
            dw.Line(
                vx,
                vy,
                vx + scale * x,
                vy + scale * y,
                stroke=ROD,
                stroke_width=ROD_WIDTH,
                stroke_linecap="round",
                data_ray=f"angle:{index}",
            )
        )
        drawing.append(rod)
    drawing.append(bead(clay, vx, vy, ROD_WIDTH * 0.75, "#b9a6ee"))
    picture.fact("angle", group="angle", degrees=degrees)
    return picture


# ---------------------------------------------------------------------------- planets


def scattered(seed: str, count: int) -> Iterator[tuple[float, float, float]]:
    """Fixed pseudo-random (angle, distance, size) triples, the same on every run."""
    state = int(hashlib.sha256(seed.encode()).hexdigest()[:8], 16)
    for _ in range(count):
        values = []
        for _ in range(3):
            state = (1103515245 * state + 12345) % 2**31
            values.append(state / 2**31)
        yield values[0] * 2 * math.pi, values[1], values[2]


def blob(cx: float, cy: float, r: float, points: list[tuple[float, float]], colour: str) -> dw.Path:
    """A smooth closed lump through points given in planet radii."""
    corners = [(cx + x * r, cy + y * r) for x, y in points]
    path = dw.Path(fill=colour)
    mids = [
        ((x0 + x1) / 2, (y0 + y1) / 2)
        for (x0, y0), (x1, y1) in zip(corners, corners[1:] + corners[:1], strict=True)
    ]
    path.M(*mids[-1])
    for corner, mid in zip(corners, mids, strict=True):
        path.Q(*corner, *mid)
    return path.Z()


def craters(
    name: str, cx: float, cy: float, r: float, count: int, lip: str, bowl: str
) -> list[Any]:
    """Pressed-in dents spread over the whole face: a dark bowl inside a raised lip. A golden-angle
    spiral keeps them apart; the seed only varies their sizes."""
    shapes: list[Any] = []
    for index, (wobble, nudge, size) in enumerate(scattered(name, count)):
        d = r * min(0.82, 0.8 * math.sqrt((index + 0.5) / count) + 0.12 * (nudge - 0.5))
        angle = index * 2.39996 + len(name) + 0.4 * math.sin(wobble)
        x, y, cr = cx + d * math.cos(angle), cy + d * math.sin(angle), (0.04 + 0.16 * size**2) * r
        shapes.append(dw.Circle(x, y, cr, fill=bowl, stroke=lip, stroke_width=0.35 * cr))
    return shapes


# Earth seen over Africa and Europe, with South America at the edge, in planet radii.
LAND, DESERT = "#5fbb5b", "#a8875a"
EARTH = (
    (  # Africa
        [
            (-0.36, -0.2),
            (-0.24, -0.3),
            (0.05, -0.34),
            (0.22, -0.3),
            (0.38, -0.27),
            (0.48, -0.12),
            (0.58, 0.0),
            (0.7, -0.02),
            (0.6, 0.18),
            (0.52, 0.32),
            (0.48, 0.5),
            (0.36, 0.62),
            (0.22, 0.72),
            (0.12, 0.58),
            (0.08, 0.36),
            (0.02, 0.14),
            (-0.14, 0.08),
            (-0.32, 0.04),
            (-0.42, -0.08),
        ],
        LAND,
    ),
    (  # Europe
        [
            (-0.34, -0.42),
            (-0.2, -0.42),
            (-0.1, -0.5),
            (0.04, -0.44),
            (0.12, -0.36),
            (0.16, -0.44),
            (0.28, -0.42),
            (0.46, -0.38),
            (0.62, -0.46),
            (0.66, -0.66),
            (0.4, -0.8),
            (0.14, -0.86),
            (0.02, -0.74),
            (-0.1, -0.64),
            (-0.22, -0.56),
            (-0.32, -0.52),
        ],
        LAND,
    ),
    (  # Arabia
        [(0.5, -0.24), (0.7, -0.22), (0.84, -0.06), (0.72, 0.02), (0.6, -0.08)],
        DESERT,
    ),
    (  # South America
        [
            (-0.94, 0.02),
            (-0.78, 0.04),
            (-0.64, 0.18),
            (-0.66, 0.36),
            (-0.76, 0.52),
            (-0.86, 0.66),
            (-0.95, 0.4),
        ],
        LAND,
    ),
    (  # the Sahara
        [
            (-0.3, -0.18),
            (-0.1, -0.26),
            (0.2, -0.24),
            (0.4, -0.18),
            (0.34, -0.04),
            (0.06, -0.02),
            (-0.24, -0.04),
        ],
        DESERT,
    ),
)


VENUS_SWIRLS = (
    (-0.64, 0.34, "#d4ad60"),
    (-0.26, -0.32, "#fff6dc"),
    (0.08, 0.36, "#cfa458"),
    (0.44, -0.28, "#fff6dc"),
    (0.72, 0.22, "#d4ad60"),
)


def planet_surface(name: str, cx: float, cy: float, r: float) -> list[Any]:
    shapes: list[Any] = []
    if name == "mercury":
        shapes.append(dw.Circle(cx, cy, r, fill="#aaa5a9"))
        shapes += craters(name, cx, cy, r, 13, "#c4bfc3", "#77717a")
    elif name == "venus":
        shapes.append(dw.Circle(cx, cy, r, fill="#ecc785"))
        # Thick clouds: curved, swirling streaks rather than straight bands.
        for k, (y, bend, colour) in enumerate(VENUS_SWIRLS):
            streak = dw.Path(
                fill="none",
                stroke=colour,
                stroke_width=0.2 * r,
                stroke_linecap="round",
                stroke_opacity=1,
            )
            x0 = cx + (-0.95 + 0.12 * (k % 2)) * r
            streak.M(x0, cy + y * r).C(
                cx - 0.4 * r,
                cy + (y + bend) * r,
                cx + 0.3 * r,
                cy + (y - bend) * r,
                cx + 0.95 * r,
                cy + (y - 0.1) * r,
            )
            shapes.append(streak)
    elif name == "earth":
        shapes.append(dw.Circle(cx, cy, r, fill="#3b8fde"))
        for outline, colour in EARTH:
            shapes.append(blob(cx, cy, r, outline, colour))
        for x, y, w in (
            (-0.1, -0.9, 0.34),
            (0.5, 0.82, 0.3),
            (-0.5, -0.62, 0.2),
            (0.82, 0.3, 0.16),
        ):
            puff = dw.Group(fill="#ffffff")
            for dx, dy, size in ((-0.6, 0.02, 0.3), (0, -0.03, 0.44), (0.6, 0.02, 0.34)):
                puff.append(dw.Circle(cx + (x + dx * w) * r, cy + (y + dy) * r, size * w * r))
            shapes.append(puff)
    elif name == "mars":
        shapes.append(dw.Circle(cx, cy, r, fill="#c9572f"))
        shapes.append(
            blob(
                cx,
                cy,
                r,
                [(-0.6, -0.1), (-0.1, -0.3), (0.4, -0.05), (0.1, 0.25), (-0.4, 0.3)],
                "#a8401f",
            )
        )
        shapes += craters(name, cx, cy, r, 8, "#dc7a52", "#933619")
        # A small white polar cap, inside the ball near its top.
        shapes.append(
            blob(
                cx,
                cy - 0.74 * r,
                r,
                [
                    (-0.3, 0.0),
                    (-0.18, -0.1),
                    (0.04, -0.13),
                    (0.26, -0.08),
                    (0.32, 0.03),
                    (0.1, 0.09),
                    (-0.16, 0.08),
                ],
                "#f8e8de",
            )
        )
    elif name == "jupiter":
        shapes.append(dw.Circle(cx, cy, r, fill="#ecd0a8"))
        bands = ("#c88654", "#f7e8cf", "#b56a43", "#f4d9b3", "#c88654", "#f7e8cf", "#d39b6b")
        for k, colour in enumerate(bands):
            y = cy - r + (k + 1) * 2 * r / (len(bands) + 1)
            wave = 0.03 * r * (1 if k % 2 else -1)
            shapes.append(
                blob(
                    cx,
                    y,
                    r,
                    [
                        (-1.2, -0.09),
                        (-0.4, -0.09 - wave / r),
                        (0.4, -0.08 + wave / r),
                        (1.2, -0.09),
                        (1.2, 0.08),
                        (0.4, 0.09 + wave / r),
                        (-0.4, 0.08 - wave / r),
                        (-1.2, 0.08),
                    ],
                    colour,
                )
            )
        shapes.append(dw.Ellipse(cx + 0.3 * r, cy + 0.38 * r, 0.27 * r, 0.15 * r, fill="#e9b48f"))
        shapes.append(dw.Ellipse(cx + 0.3 * r, cy + 0.38 * r, 0.21 * r, 0.1 * r, fill="#c4432a"))
    elif name == "saturn":
        shapes.append(dw.Circle(cx, cy, r, fill="#e8c47e"))
        for k, colour in enumerate(("#cc9a4e", "#f4dfa8", "#c18a42", "#cc9a4e")):
            y = cy - 0.62 * r + k * 0.4 * r
            shapes.append(dw.Rectangle(cx - r, y - 0.07 * r, 2 * r, 0.14 * r, fill=colour))
    elif name == "uranus":
        shapes.append(dw.Circle(cx, cy, r, fill="#9fdcdf"))
        shapes.append(dw.Rectangle(cx - r, cy - 0.5 * r, 2 * r, 0.2 * r, fill="#b5e7e9"))
        shapes.append(dw.Rectangle(cx - r, cy + 0.15 * r, 2 * r, 0.18 * r, fill="#8bcfd3"))
    elif name == "neptune":
        shapes.append(dw.Circle(cx, cy, r, fill="#355ccb"))
        for k in range(3):
            y = cy - 0.45 * r + k * 0.45 * r
            shapes.append(dw.Rectangle(cx - r, y - 0.06 * r, 2 * r, 0.12 * r, fill="#2e52b8"))
        shapes.append(dw.Ellipse(cx - 0.25 * r, cy + 0.22 * r, 0.24 * r, 0.13 * r, fill="#1b3484"))
        shapes.append(
            dw.Ellipse(
                cx + 0.35 * r, cy - 0.35 * r, 0.16 * r, 0.05 * r, fill="#ffffff", fill_opacity=0.8
            )
        )
    return shapes


def ring_path(cx: float, cy: float, r: float, outer: float, inner: float, colour: str) -> dw.Path:
    """A band of Saturn's ring: an annulus of two ellipses, filled even-odd."""
    path = dw.Path(
        fill=colour,
        fill_rule="evenodd",
        transform=f"rotate({SATURN_TILT} {number(cx)} {number(cy)})",
    )
    for rx in (outer * r, inner * r):
        ry = rx * 0.3
        path.M(cx - rx, cy).A(rx, ry, 0, 1, 0, cx + rx, cy).A(rx, ry, 0, 1, 0, cx - rx, cy).Z()
    return path


RING_BANDS = ((SATURN_RING, 1.78, "#c49c5a"), (1.74, 1.5, "#e8d09a"), (1.46, 1.3, "#a87d42"))


def planet_ball(clay: Clay, name: str, cx: float, cy: float, r: float) -> dw.Group:
    """A clay planet whose ball is the circle (cx, cy, r) marked with data-planet."""
    group = dw.Group()
    group.append(
        dw.Circle(
            cx + 0.1 * r,
            cy + 0.16 * r,
            r * 1.04,
            fill="#4a3a5a",
            fill_opacity=0.22,
            filter="url(#shadow)",
        )
    )
    clip = dw.ClipPath()
    clip.append(dw.Circle(cx, cy, r))
    ball = dw.Group(
        filter=clay(
            r * 0.4, seed=len(name), grain=0, relief=0.12, lumps=r * 0.12, shine=0.2, mottle=0.1
        )
    )
    surface = dw.Group(clip_path=clip)
    base, *features = planet_surface(name, cx, cy, r)
    surface.append(base)
    raised = clay(max(1.5, r * 0.035), seed=5, grain=0.4, relief=1.2, shine=0.2)
    for feature in features:
        # Each mark is its own piece of clay pressed onto the ball, so it stands out a little.
        piece = dw.Group(filter=raised)
        piece.append(feature)
        surface.append(piece)
    ball.append(surface)
    ball.append(dw.Circle(cx, cy, r, fill="url(#ball)", data_planet=name))
    if name != "saturn":
        group.append(ball)
        return group
    # The ring's back half passes behind the ball, its front half in front of it.
    halves = []
    for top in (True, False):
        half = dw.ClipPath()
        half.append(
            dw.Rectangle(
                cx - 3 * r,
                cy - 3 * r if top else cy,
                6 * r,
                3 * r,
                transform=f"rotate({SATURN_TILT} {number(cx)} {number(cy)})",
            )
        )
        ring = dw.Group(clip_path=half)
        for outer, inner, colour in RING_BANDS:
            band = dw.Group(filter=clay(r * 0.06 + 1, seed=13, grain=0.4))
            band.append(ring_path(cx, cy, r, outer, inner, colour))
            ring.append(band)
        halves.append(ring)
    group.append(halves[0])
    group.append(ball)
    group.append(halves[1])
    return group


def sun(clay: Clay, cx: float, cy: float, r: float) -> dw.Group:
    group = dw.Group()
    glow = dw.RadialGradient(cx, cy, r * 1.4)
    glow.add_stop(0.62, "#ffcf55", 0.5)
    glow.add_stop(1, "#ffcf55", 0)
    group.append(dw.Circle(cx, cy, r * 1.4, fill=glow))
    rim = dw.Group(filter=clay(r * 0.1, seed=1))
    edge = dw.Path(fill="#ffa526")
    for step in range(721):
        a = math.radians(step / 2)
        rr = r * (1 + 0.05 * math.sin(18 * a))
        (edge.M if step == 0 else edge.L)(cx + rr * math.cos(a), cy + rr * math.sin(a))
    rim.append(edge.Z())
    group.append(rim)
    body = dw.Group(filter=clay(r * 0.3, seed=2, grain=1.6, relief=0.5))
    body.append(dw.Circle(cx, cy, r * 0.86, fill="#ffc735", data_sun="true"))
    body.append(dw.Circle(cx, cy, r * 0.86, fill="url(#ball)"))
    group.append(body)
    return group


Placed = tuple[str, float, float, float]  # a planet's name, centre and radius


def solar_layout(planets: list[str]) -> tuple[float, float, list[Placed]]:
    """Place each planet on a flattened orbit around a Sun at the left edge.

    Returns the picture's width, the Sun's radius and each planet's (name, x, y, radius). Planets
    sit left to right in order from the Sun, a little above and below the middle line in turn."""
    sun_r = HEIGHT * 0.46
    x = sun_r * 0.5 + 70
    placed: list[Placed] = []
    for index, name in enumerate(planets):
        r = float(DRAWN_RADIUS[name])
        reach = r * SATURN_RING * 0.97 if name == "saturn" else r
        x += reach
        dy = (-1) ** index * min(70.0, HEIGHT / 2 - r - 40)
        placed.append((name, x, HEIGHT / 2 + dy, r))
        x += reach + 46
    return x + 24, sun_r, placed


ORBIT_FLATNESS = 0.42  # minor over major axis of every orbit


def solar_system(planets: tuple[str, ...] = PLANETS) -> Picture:
    """The Sun at the left and the given planets on their orbits, in order from the Sun, sized in
    their true order. Records an `orbits` fact."""
    if not planets or any(p not in PLANETS for p in planets) or len(set(planets)) != len(planets):
        raise DiagramError(f"planets come from {', '.join(PLANETS)}")
    ordered = sorted(planets, key=PLANETS.index)
    width, sun_r, placed = solar_layout(ordered)
    picture = Picture(width)
    drawing, clay = picture.drawing, picture.clay
    sx, sy = -sun_r * 0.5, HEIGHT / 2
    for name, x, y, _ in placed:
        # The orbit through the planet's centre: (dx/a)² + (dy/(k·a))² = 1.
        dx, dy = x - sx, y - sy
        a = math.sqrt(dx**2 + (dy / ORBIT_FLATNESS) ** 2)
        drawing.append(
            dw.Ellipse(
                sx,
                sy,
                a,
                a * ORBIT_FLATNESS,
                fill="none",
                stroke="#a99fcf",
                stroke_width=5,
                stroke_opacity=0.75,
                data_orbit=name,
            )
        )
    drawing.append(sun(clay, sx, sy, sun_r))
    for name, x, y, r in placed:
        drawing.append(planet_ball(clay, name, x, y, r))
    picture.fact("orbits", planets=ordered)
    return picture


def planet(name: str) -> Picture:
    """The Sun or one planet, alone. Records a `body` fact."""
    if name not in BODIES:
        raise DiagramError(f"the body is one of {', '.join(BODIES)}")
    width, height = (800, 480) if name == "saturn" else (640, 640)
    picture = Picture(width, height)
    drawing, clay = picture.drawing, picture.clay
    if name == "sun":
        drawing.append(sun(clay, width / 2, height / 2, height * 0.32))
    elif name == "saturn":
        drawing.append(planet_ball(clay, name, width / 2, height / 2, width * 0.42 / SATURN_RING))
    else:
        drawing.append(planet_ball(clay, name, width / 2, height / 2, height * 0.4))
    picture.fact("body", name=name)
    return picture


# ---------------------------------------------------------------------------- clocks

DIAL = "#fffaf0"
RIM = "#b9a6ee"
HOUR_HAND = "#5b4a7a"
MINUTE_HAND = "#f08a5d"
SHADE = "#ffd86e"


def towards(cx: float, cy: float, length: float, minutes: float) -> tuple[float, float]:
    """The point `length` from the centre in the direction a minute hand points at `minutes`."""
    a = math.radians(minutes * 6)
    # Rounded, because the last digit of sin and cos differs between macOS and Linux.
    return round(cx + length * math.sin(a), 6), round(cy - length * math.cos(a), 6)


def clock(
    picture: Picture,
    cx: float,
    cy: float,
    r: float,
    hour: int,
    minute: int,
    numbers: Iterable[int] = (12, 3, 6, 9),
    shade: int | None = None,
    group: str = "clock",
    minute_ticks: bool = False,
    hands: str = "both",
    emphasis: str | None = None,
    look: str = "flat",
) -> None:
    """A clock face showing hour:minute, with the hour `numbers` written on it. With `shade`
    (minutes that divide the hour), the face is cut into equal sectors of that many minutes from
    12, and the first is shaded. With `minute_ticks`, all 60 minute ticks are drawn. With
    `hands="hour"` only the hour hand is drawn (longer and thicker, for a first lesson); with
    `emphasis` "hour" or "minute", that hand is drawn thicker and the other thinner. Records a
    `clock` fact, and a `parts` fact when shaded. The face's numbers, when it holds all 12, are
    marked `data-face`: reading them is the task, so they may spell the answer.

    `look="flat"` is the first look, kept so bundled pictures redraw byte for byte; `look="clay"`
    (also `clay_clock`) is the hand-modelled look new pictures use."""
    whole(hour, "hour", 1, 12)
    whole(minute, "minute", 0, 59)
    numbers = tuple(numbers)
    if any(isinstance(n, bool) or n not in range(1, 13) for n in numbers):
        raise DiagramError("clock numbers run from 1 to 12")
    if hands not in ("both", "hour"):
        raise DiagramError('hands is "both" or "hour"')
    if emphasis not in (None, "hour", "minute") or (emphasis == "minute" and hands == "hour"):
        raise DiagramError('emphasis is "hour" or "minute", and "minute" needs both hands')
    if look not in ("flat", "clay"):
        raise DiagramError('look is "flat" or "clay"')
    if look == "clay":
        clay_face(
            picture, cx, cy, r, hour, minute, numbers, shade, group, minute_ticks, hands, emphasis
        )
        return
    drawing, clay = picture.drawing, picture.clay
    drawing.append(shadow(cx + 0.06 * r, cy + 0.08 * r, r * 1.02, r * 1.02, 0.18))
    rim = dw.Group(filter=clay(r * 0.08, seed=3, grain=0.5))
    rim.append(dw.Circle(cx, cy, r, fill=RIM))
    drawing.append(rim)
    face_r = r * 0.86
    face = dw.Group(filter=clay(r * 0.05, seed=8, grain=0.4, relief=0.5))
    face.append(dw.Circle(cx, cy, face_r, fill=DIAL))
    drawing.append(face)
    if shade is not None:
        if isinstance(shade, bool) or not isinstance(shade, int) or shade < 1 or 60 % shade:
            raise DiagramError("shade is a number of minutes that divides the hour")
        sectors = 60 // shade
        for index in range(sectors):
            (x0, y0), (x1, y1) = (
                towards(cx, cy, face_r, index * shade),
                towards(cx, cy, face_r, (index + 1) * shade),
            )
            big = 1 if shade > 30 else 0
            drawing.append(
                dw.Path(
                    f"M{number(cx)},{number(cy)} L{number(x0)},{number(y0)}"
                    f" A{number(face_r)},{number(face_r)} 0 {big} 1 {number(x1)},{number(y1)} Z",
                    fill=SHADE if index == 0 else DIAL,
                    stroke="#d9cbb8",
                    stroke_width=3,
                    data_part=f"{group}-dial",
                    data_shaded="1" if index == 0 else "0",
                )
            )
        picture.fact("parts", group=f"{group}-dial", parts=sectors, shaded=1)
    major = {"data_minute_tick": group} if minute_ticks else {}
    for step in range(12):
        (x0, y0), (x1, y1) = (
            towards(cx, cy, face_r * 0.97, step * 5),
            towards(cx, cy, face_r * (0.88 if step % 3 == 0 else 0.91), step * 5),
        )
        drawing.append(
            dw.Line(
                x0,
                y0,
                x1,
                y1,
                stroke=INK_SOFT,
                stroke_width=r * (0.028 if step % 3 == 0 else 0.018),
                stroke_linecap="round",
                **major,
            )
        )
    if minute_ticks:
        for tick in range(60):
            if tick % 5 == 0:
                continue
            (x0, y0), (x1, y1) = (
                towards(cx, cy, face_r * 0.97, tick),
                towards(cx, cy, face_r * 0.925, tick),
            )
            drawing.append(
                dw.Line(
                    x0,
                    y0,
                    x1,
                    y1,
                    stroke=INK_SOFT,
                    stroke_width=r * 0.012,
                    stroke_linecap="round",
                    data_minute_tick=group,
                )
            )
        picture.fact("minutes", group=group, ticks=60)
    marks = {"data_face": group} if len(set(numbers)) == 12 else {}
    for value in numbers:
        x, y = towards(cx, cy, face_r * 0.74, value * 5)
        picture.label(x, y, str(value), size=r * 0.2, **marks)
    hand_group = dw.Group(filter=clay(r * 0.03, seed=4, grain=0.3))
    specs = [("hour", 0.4, 0.075, HOUR_HAND, (hour % 12) * 5 + minute / 12)]
    if hands == "hour":
        specs = [("hour", 0.52, 0.1, HOUR_HAND, (hour % 12) * 5 + minute / 12)]
    else:
        specs.append(("minute", 0.58, 0.05, MINUTE_HAND, minute))
    for name, length, width, colour, position in specs:
        if emphasis is not None:
            width *= 1.4 if name == emphasis else 0.75
        x, y = towards(cx, cy, face_r * length, position)
        hand_group.append(
            dw.Line(
                cx,
                cy,
                x,
                y,
                stroke=colour,
                stroke_width=r * width,
                stroke_linecap="round",
                data_hand=f"{group}:{name}",
            )
        )
    drawing.append(hand_group)
    drawing.append(bead(clay, cx, cy, r * 0.06, "#ffd86e"))
    drawing.append(dw.Circle(cx, cy, face_r, fill="none", stroke="none", data_dial=group))
    extra = {"hands": "hour"} if hands == "hour" else {}
    picture.fact("clock", group=group, hour=hour, minute=minute, **extra)


# ---------------------------------------------------------------------------- clay clocks

TAG = "#8fd6c4"
CLOCK_GAP = 0.35  # between clocks, in radii
CREAM = "#fff0d2"
PEACH = "#f6b99f"
PEACH_DARK = "#e39f84"
LILAC = "#b9a6ee"
BUTTER = "#f9d977"
PLUM = "#6e5a86"
PURPLE_HAND = "#8068b8"
CORAL_HAND = "#f0775a"
DENT = "#dcc196"
MINT_SCREEN = "#d9f0df"
BODY = "#f8c9b0"


def wobbly(
    cx: float,
    cy: float,
    rx: float,
    ry: float,
    seed: int,
    amp: float,
    power: float = 2.0,
) -> str:
    """A closed smooth outline round (cx, cy): an ellipse (power 2) or a rounder-cornered box
    (higher power) whose edge a hand has made gently uneven, `amp` being the unevenness as a
    share of the size. The same seed gives the same outline."""
    rng = random.Random(seed)
    phases = [rng.uniform(0, 2 * math.pi) for _ in range(3)]
    count = 72
    points = []
    for index in range(count):
        t = 2 * math.pi * index / count
        bump = 1 + amp * (
            0.5 * math.sin(2 * t + phases[0])
            + 0.3 * math.sin(3 * t + phases[1])
            + 0.2 * math.sin(5 * t + phases[2])
        )
        c, s = math.cos(t), math.sin(t)
        points.append(
            (
                cx + rx * bump * math.copysign(abs(c) ** (2 / power), c),
                cy + ry * bump * math.copysign(abs(s) ** (2 / power), s),
            )
        )
    middles = [
        ((x0 + x1) / 2, (y0 + y1) / 2)
        for (x0, y0), (x1, y1) in zip(points, points[1:] + points[:1], strict=True)
    ]
    path = f"M{number(middles[-1][0])},{number(middles[-1][1])}"
    for (x, y), (mx, my) in zip(points, middles, strict=True):
        path += f" Q{number(x)},{number(y)} {number(mx)},{number(my)}"
    return path + " Z"


def dropped(picture: Picture, soften: float, dx: float, dy: float, opacity: float) -> str:
    """A soft cast shadow filter that covers the whole picture, so it never clips."""
    fid = "cast-" + "-".join(number(v).replace(".", "_") for v in (soften, dx, dy, opacity))
    if fid not in picture.clay.made:
        picture.clay.made.add(fid)
        picture.drawing.append_def(
            dw.Raw(
                f'<filter id="{fid}" filterUnits="userSpaceOnUse" x="0" y="0"'
                f' width="{number(picture.width)}" height="{number(picture.height)}">'
                f'<feGaussianBlur in="SourceAlpha" stdDeviation="{number(soften)}"/>'
                f'<feOffset dx="{number(dx)}" dy="{number(dy)}" result="cast"/>'
                f'<feFlood flood-color="#4a3a5a" flood-opacity="{number(opacity)}"/>'
                '<feComposite in2="cast" operator="in" result="shade"/>'
                '<feMerge><feMergeNode in="shade"/><feMergeNode in="SourceGraphic"/></feMerge>'
                "</filter>"
            )
        )
    return f"url(#{fid})"


def modelled(
    picture: Picture,
    cx: float,
    cy: float,
    r: float,
    soften: float,
    seed: int,
    grain: float = 0.4,
    cast: float = 0.0,
    mottle: float = 0.05,
) -> dw.Group:
    """A group already in the picture whose children are modelled in matte clay, with a soft
    cast shadow when `cast` is above 0. A transparent square the size of the clock goes in
    first: the filter's region follows the group's box, and a hand that is a thin line would
    otherwise have its ends clipped."""
    inner = dw.Group(filter=picture.clay(soften, seed=seed, grain=grain, shine=0.06, mottle=mottle))
    inner.append(dw.Rectangle(cx - 1.2 * r, cy - 1.2 * r, 2.4 * r, 2.4 * r, fill="none"))
    if cast:
        outer = dw.Group(filter=dropped(picture, r * 0.02, r * 0.02, r * 0.03, cast))
        outer.append(inner)
        picture.drawing.append(outer)
    else:
        picture.drawing.append(inner)
    return inner


def raised_label(
    picture: Picture, group: dw.Group, x: float, y: float, text: str, size: float, **marks: str
) -> None:
    """A label put into a modelled group, so its digits look like rolled clay."""
    drawing = picture.drawing
    count = len(drawing.elements)
    picture.label(x, y, text, size=size, **marks)
    for element in drawing.elements[count:]:
        group.append(element)
    del drawing.elements[count:]


def clay_face(
    picture: Picture,
    cx: float,
    cy: float,
    r: float,
    hour: int,
    minute: int,
    numbers: tuple[int, ...],
    shade: int | None,
    group: str,
    minute_ticks: bool,
    hands: str,
    emphasis: str | None,
) -> None:
    """The hand-modelled clock behind `clock(look="clay")`: a peach coil rim with two lilac
    feet and two butter bells, a cream dial with a few thumb dents, pellet hour marks, raised
    numbers and chunky clay hands. The marks, numbers and hands are exactly where the clock's
    facts say; only the outlines and dents are uneven, and all of it is seeded."""
    drawing = picture.drawing
    face_r = r * 0.86
    for spot, colour in ((180, LILAC), (0, BUTTER)):
        for side in (-1, 1):
            x, y = towards(cx, cy, r * 1.0, (spot + side * 35) / 6)
            knob = modelled(picture, x, y, r * 0.1, r * 0.03, 11 + side + spot, grain=0.2, cast=0.2)
            knob.append(dw.Circle(x, y, r * 0.1, fill=colour))
    ring = modelled(picture, cx, cy, r, r * 0.07, 3, grain=0.6, cast=0.28)
    ring.append(dw.Path(wobbly(cx, cy, r, r, 21, 0.012), fill=PEACH))
    drawing.append(
        dw.Circle(
            cx,
            cy,
            r * 0.93,
            fill="none",
            stroke=PEACH_DARK,
            stroke_width=r * 0.012,
            stroke_opacity=0.55,
        )
    )
    dial = modelled(picture, cx, cy, r, r * 0.04, 8, grain=0.35, mottle=0.04)
    dial.append(dw.Path(wobbly(cx, cy, face_r, face_r, 5, 0.006), fill=CREAM))
    for angle, reach, size in (
        (75, 0.46, 0.07),
        (165, 0.5, 0.06),
        (255, 0.42, 0.075),
        (320, 0.5, 0.06),
    ):
        x, y = towards(cx, cy, face_r * reach, angle / 6)
        drawing.append(
            dw.Ellipse(
                x, y, r * size * 1.3, r * size, fill=DENT, fill_opacity=0.45, filter="url(#shadow)"
            )
        )
    if shade is not None:
        if isinstance(shade, bool) or not isinstance(shade, int) or shade < 1 or 60 % shade:
            raise DiagramError("shade is a number of minutes that divides the hour")
        sectors = 60 // shade
        pad = modelled(picture, cx, cy, r, r * 0.02, 17, grain=0.5, cast=0.0)
        lines = dw.Group()
        for index in range(sectors):
            (x0, y0), (x1, y1) = (
                towards(cx, cy, face_r, index * shade),
                towards(cx, cy, face_r, (index + 1) * shade),
            )
            big = 1 if shade > 30 else 0
            outline = (
                f"M{number(cx)},{number(cy)} L{number(x0)},{number(y0)}"
                f" A{number(face_r)},{number(face_r)} 0 {big} 1 {number(x1)},{number(y1)} Z"
            )
            part = dw.Path(
                outline,
                fill=BUTTER if index == 0 else "none",
                data_part=f"{group}-dial",
                data_shaded="1" if index == 0 else "0",
            )
            (pad if index == 0 else lines).append(part)
            lines.append(
                dw.Line(cx, cy, x0, y0, stroke=DENT, stroke_width=r * 0.012, stroke_linecap="round")
            )
        drawing.append(lines)
        picture.fact("parts", group=f"{group}-dial", parts=sectors, shaded=1)
    marks_group = modelled(picture, cx, cy, r, r * 0.02, 13, grain=0.3, cast=0.2)
    tick_mark = {"data_minute_tick": group} if minute_ticks else {}
    for step in range(12):
        big = step % 3 == 0
        (x0, y0), (x1, y1) = (
            towards(cx, cy, face_r * 0.905, step * 5),
            towards(cx, cy, face_r * 0.925, step * 5),
        )
        marks_group.append(
            dw.Line(
                x0,
                y0,
                x1,
                y1,
                stroke=PLUM,
                stroke_width=r * (0.1 if big else 0.07),
                stroke_linecap="round",
                **tick_mark,
            )
        )
    if minute_ticks:
        pressed = dw.Group()
        for tick in range(60):
            if tick % 5 == 0:
                continue
            (x0, y0), (x1, y1) = (
                towards(cx, cy, face_r * 0.965, tick),
                towards(cx, cy, face_r * 0.915, tick),
            )
            pressed.append(
                dw.Line(
                    x0 + r * 0.006,
                    y0 + r * 0.008,
                    x1 + r * 0.006,
                    y1 + r * 0.008,
                    stroke="#fff8e8",
                    stroke_width=r * 0.016,
                    stroke_linecap="round",
                )
            )
        for tick in range(60):
            if tick % 5 == 0:
                continue
            (x0, y0), (x1, y1) = (
                towards(cx, cy, face_r * 0.965, tick),
                towards(cx, cy, face_r * 0.915, tick),
            )
            pressed.append(
                dw.Line(
                    x0,
                    y0,
                    x1,
                    y1,
                    stroke="#a98d6a",
                    stroke_width=r * 0.016,
                    stroke_linecap="round",
                    **tick_mark,
                )
            )
        drawing.append(pressed)
        picture.fact("minutes", group=group, ticks=60)
    face_marks = {"data_face": group} if len(set(numbers)) == 12 else {}
    digits = modelled(picture, cx, cy, r, r * 0.012, 19, grain=0.15, cast=0.3, mottle=0)
    for value in numbers:
        x, y = towards(cx, cy, face_r * 0.68, value * 5)
        raised_label(picture, digits, x, y, str(value), r * 0.23, **face_marks)
    specs = [("hour", 0.34, 0.12, PURPLE_HAND, (hour % 12) * 5 + minute / 12, 0)]
    if hands == "hour":
        specs = [("hour", 0.46, 0.125, PURPLE_HAND, (hour % 12) * 5 + minute / 12, 0)]
    else:
        specs.append(("minute", 0.5, 0.07, CORAL_HAND, minute, 1))
    for name, length, width, colour, position, seed in specs:
        if emphasis is not None:
            width *= 1.35 if name == emphasis else 0.8
        roll = modelled(picture, cx, cy, r, r * 0.03, 4 + seed, grain=0.3, cast=0.3)
        x, y = towards(cx, cy, face_r * length, position)
        roll.append(
            dw.Line(
                cx,
                cy,
                x,
                y,
                stroke=colour,
                stroke_width=r * width,
                stroke_linecap="round",
                data_hand=f"{group}:{name}",
            )
        )
    hub = modelled(picture, cx, cy, r, r * 0.03, 6, grain=0.2, cast=0.25)
    hub.append(dw.Circle(cx, cy, r * 0.075, fill=BUTTER))
    drawing.append(dw.Circle(cx, cy, face_r, fill="none", stroke="none", data_dial=group))
    extra = {"hands": "hour"} if hands == "hour" else {}
    picture.fact("clock", group=group, hour=hour, minute=minute, **extra)


def clay_clock(
    picture: Picture,
    cx: float,
    cy: float,
    r: float,
    hour: int,
    minute: int,
    numbers: Iterable[int] = (12, 3, 6, 9),
    shade: int | None = None,
    group: str = "clock",
    minute_ticks: bool = False,
    hands: str = "both",
    emphasis: str | None = None,
) -> None:
    """`clock` in the hand-modelled clay look that new pictures use."""
    clock(
        picture,
        cx,
        cy,
        r,
        hour,
        minute,
        numbers,
        shade,
        group,
        minute_ticks,
        hands,
        emphasis,
        look="clay",
    )


def clocks_width(count: int, r: float = 210) -> float:
    """The width of a picture holding `count` clocks of radius `r` side by side."""
    return count * 2 * r + (count - 1) * CLOCK_GAP * r + 0.4 * r


def clocks(
    picture: Picture,
    times: Sequence[tuple[int, int]],
    r: float = 210,
    cy: float = 250,
    numbers: Iterable[int] = range(1, 13),
    group: str = "clock",
    **options: Any,
) -> None:
    """2 or 3 clay clocks side by side, centred in the picture, each at its (hour, minute) and
    with a round mint clay tag 1, 2, 3 under it, so a child can answer "clock 2". Clock i is the
    group `{group}-{i}` with its own `clock` fact (`options` go to `clock`), and a `tags` fact
    records which tag belongs under which clock. The tags are marked `data-tag`: they list every
    clock, as a scale's labels list its values, so they may spell the answer."""
    if len(times) not in (2, 3):
        raise DiagramError("draw 2 or 3 clocks")
    numbers = tuple(numbers)
    options.setdefault("look", "clay")
    pitch = (2 + CLOCK_GAP) * r
    left = picture.width / 2 - pitch * (len(times) - 1) / 2
    for index, (hour, minute) in enumerate(times, start=1):
        x = left + pitch * (index - 1)
        clock(picture, x, cy, r, hour, minute, numbers, group=f"{group}-{index}", **options)
        disc = modelled(
            picture, x, cy + 1.4 * r, r * 0.3, r * 0.06, 30 + index, grain=0.3, cast=0.3
        )
        disc.append(
            dw.Path(wobbly(x, cy + 1.4 * r, r * 0.25, r * 0.25, 40 + index, 0.015), fill=TAG)
        )
        digit = modelled(
            picture, x, cy + 1.4 * r, r * 0.3, r * 0.012, 50, grain=0.1, cast=0.25, mottle=0
        )
        raised_label(
            picture, digit, x, cy + 1.4 * r, str(index), r * 0.36, data_tag=f"{group}-{index}"
        )
    picture.fact(
        "tags",
        group=group,
        clocks=[f"{group}-{index}" for index in range(1, len(times) + 1)],
        tags=[str(index) for index in range(1, len(times) + 1)],
    )


def digital_clock(
    picture: Picture,
    cx: float,
    cy: float,
    hour: int,
    minute: int,
    width: float = 520,
    group: str = "digital",
) -> None:
    """A clay digital clock on two little feet, whose pale mint screen shows h:mm on 24 hours,
    the hour without a leading zero and the minutes with two digits (3:00, 7:20, 15:30, 0:10),
    centred. Records a `digital` fact. The time is marked `data-reads`: reading the display is the
    task, so it may spell the answer."""
    whole(hour, "hour", 0, 23)
    whole(minute, "minute", 0, 59)
    height = width * 0.46
    for side in (-1, 1):
        foot = modelled(picture, cx, cy, width, height * 0.05, 60 + side, grain=0.2, cast=0.2)
        foot.append(
            dw.Circle(cx + side * width * 0.32, cy + height * 0.5, height * 0.1, fill=LILAC)
        )
    body = modelled(picture, cx, cy, width, height * 0.08, 61, grain=0.6, cast=0.3)
    body.append(dw.Path(wobbly(cx, cy, width / 2, height / 2, 62, 0.012, power=5), fill=BODY))
    inset_w, inset_h = width * 0.84, height * 0.68
    screen = modelled(picture, cx, cy, width, height * 0.03, 63, grain=0.2, mottle=0.03)
    screen.append(
        dw.Rectangle(
            cx - inset_w / 2,
            cy - inset_h / 2,
            inset_w,
            inset_h,
            rx=height * 0.1,
            fill=MINT_SCREEN,
            data_screen=group,
        )
    )
    digits = modelled(picture, cx, cy, width, height * 0.012, 64, grain=0.1, cast=0.3, mottle=0)
    raised_label(picture, digits, cx, cy, f"{hour}:{minute:02d}", inset_h * 0.72, data_reads=group)
    picture.fact("digital", group=group, hour=hour, minute=minute)


INK_SOFT = "#7a6a8a"


# ---------------------------------------------------------------------------- rulers

WOOD = ("#f4c063", "#ffe3a3")


def ruler(
    picture: Picture,
    x0: float,
    x1: float,
    y: float,
    end: Fraction | int = 1,
    step: Fraction = Fraction(1, 4),
    labels: tuple[Fraction | int, ...] = (0, 1),
    bands: Fraction | None = None,
    thickness: float = 96,
    group: str = "ruler",
) -> None:
    """A clay measuring stick from 0 at x0 to `end` at x1, its top edge at y, with a tick every
    `step` and the `labels` written under their ticks. With `bands`, the stick is coloured in
    alternate equal bands of that length. Records a `scale` fact, and a `parts` fact for bands."""
    end, step = Fraction(end), Fraction(step)
    if end <= 0 or step <= 0 or end % step:
        raise DiagramError("the stick's end must be a whole number of steps")
    count = int(end / step)
    ticks = [step * k for k in range(count + 1)]
    if any(Fraction(value) not in ticks for value in labels):
        raise DiagramError("every label sits on a tick")

    def at(value: Fraction) -> float:
        return x0 + (x1 - x0) * float(value / end)

    drawing, clay = picture.drawing, picture.clay
    drawing.append(shadow((x0 + x1) / 2 + 14, y + thickness + 10, (x1 - x0) / 2, 16, 0.18))
    stick = dw.Group(filter=clay(thickness * 0.12, seed=12, grain=0.6, relief=0.6))
    if bands is None:
        stick.append(dw.Rectangle(x0, y, x1 - x0, thickness, fill=WOOD[0]))
    else:
        bands = Fraction(bands)
        if end % bands:
            raise DiagramError("the bands must divide the stick")
        pieces = int(end / bands)
        for index in range(pieces):
            left, right = at(bands * index), at(bands * (index + 1))
            stick.append(
                dw.Rectangle(
                    left,
                    y,
                    right - left,
                    thickness,
                    fill=WOOD[index % 2],
                    data_part=f"{group}-bands",
                    data_shaded="0",
                )
            )
        picture.fact("parts", group=f"{group}-bands", parts=pieces, shaded=None)
    drawing.append(stick)
    drawing.append(dw.Rectangle(x0, y, x1 - x0, thickness, fill="none", stroke=CUT, stroke_width=3))
    for value in ticks:
        x = at(value)
        long = value.denominator == 1
        half = value.denominator == 2
        length = thickness * (0.85 if long else 0.66 if half else 0.42)
        drawing.append(
            dw.Line(
                x,
                y,
                x,
                y + length,
                stroke=INK,
                stroke_width=thickness * (0.1 if long else 0.08 if half else 0.06),
                stroke_linecap="butt",
                data_tick=group,
                data_value=str(value),
            )
        )
    for written in labels:
        value = Fraction(written)
        picture.label(
            at(value),
            y + thickness * 1.6,
            str(value),
            size=thickness * 0.75,
            data_at=group,
            data_value=str(value),
        )
    picture.fact(
        "scale",
        group=group,
        ticks=[str(value) for value in ticks],
        labels=[str(Fraction(value)) for value in labels],
    )


# ---------------------------------------------------------------------------- strips and blocks

DARK = "#2e2836"
LIGHT = "#fff4dc"


def strip(
    picture: Picture,
    cx: float,
    cy: float,
    cells: int,
    shaded: int,
    size: float = 120,
    group: str = "strip",
) -> None:
    """A clay strip of `cells` equal square cells centred on (cx, cy), the first `shaded` dark.
    Records a `parts` fact."""
    whole(cells, "cells", 1, 24)
    whole(shaded, "shaded cells", 0, cells)
    drawing, clay = picture.drawing, picture.clay
    left, top = cx - cells * size / 2, cy - size / 2
    drawing.append(shadow(cx + 12, cy + size * 0.62, cells * size / 2, size * 0.18, 0.18))
    for index in range(cells):
        on = index < shaded
        cell = dw.Group(filter=clay(size * 0.06, seed=9 + index % 3, grain=0.5, relief=0.6))
        cell.append(
            dw.Rectangle(
                left + index * size,
                top,
                size,
                size,
                fill=DARK if on else LIGHT,
                stroke=CUT,
                stroke_width=4,
                stroke_opacity=0.8,
                data_part=group,
                data_shaded="1" if on else "0",
            )
        )
        drawing.append(cell)
    picture.fact("parts", group=group, parts=cells, shaded=shaded)


CUBE = "#f6b26b"
ADDED = "#8ec5f0"  # the second addend
CUBE_EDGES = {ADDED: "#4f8cc0"}
CROSS = "#d8343f"
ARC = "#e8604a"


def arrow_head(x: float, y: float, dx: float, dy: float, size: float, **marks: str) -> dw.Path:
    """A solid arrow head with its tip at (x, y), pointing along (dx, dy). The path starts at
    the tip."""
    length = math.hypot(dx, dy)
    ux, uy = dx / length, dy / length
    bx, by = x - ux * size, y - uy * size
    points = [(x, y), (bx - uy * size * 0.6, by + ux * size * 0.6)]
    points.append((bx + uy * size * 0.6, by - ux * size * 0.6))
    d = "M" + " L".join(f"{number(px)},{number(py)}" for px, py in points) + " Z"
    return dw.Path(d, fill=ARC, stroke=ARC, stroke_width=4, stroke_linejoin="round", **marks)


def cube(clay: Clay, x: float, y: float, size: float, colour: str = CUBE, **marks: str) -> dw.Group:
    edge = "#c4824a" if colour == CUBE else CUBE_EDGES[colour]
    piece = dw.Group(filter=clay(size * 0.12, seed=6, grain=0.4, relief=0.7))
    piece.append(
        dw.Rectangle(
            x, y, size, size, rx=size * 0.08, fill=colour, stroke=edge, stroke_width=3, **marks
        )
    )
    return piece


def cross(
    x: float, y: float, reach: float, width: float, tall: float | None = None, **marks: str
) -> list[Any]:
    """A red cross on a white edge, centred on (x, y): this one is taken away. It reaches `reach`
    each side, and `tall` up and down where that differs."""
    a, b = number(x - reach), number(x + reach)
    c, d = number(y - (tall or reach)), number(y + (tall or reach))
    path = f"M{a},{c} L{b},{d} M{b},{c} L{a},{d}"
    return [
        dw.Path(path, stroke="#ffffff", stroke_width=width * 1.8, stroke_linecap="round"),
        dw.Path(path, stroke=CROSS, stroke_width=width, stroke_linecap="round", **marks),
    ]


def flat(picture: Picture, x: float, y: float, size: float, name: str, colour: str) -> None:
    """A hundred: ten by ten cubes pressed into one clay slab, its top left corner at (x, y)."""
    edge = "#c4824a" if colour == CUBE else CUBE_EDGES[colour]
    side = 10 * size
    picture.add(shadow(x + side / 2 + 8, y + side + 2, side * 0.52, 9, 0.18))
    picture.add(
        dw.Rectangle(
            x - 3, y - 3, side + 6, side + 6, rx=8, fill=edge, data_count=name.split(":")[0]
        )
    )
    slab = dw.Group(filter=picture.clay(size * 0.14, seed=6, grain=0.3, relief=0.6))
    for row in range(10):
        for column in range(10):
            slab.append(
                dw.Rectangle(
                    x + column * size,
                    y + row * size,
                    size,
                    size,
                    fill=colour,
                    stroke=edge,
                    stroke_width=2.5,
                    data_part=f"flat-{name.split(':')[1]}",
                    data_shaded="0",
                )
            )
    picture.add(slab)
    picture.fact("parts", group=f"flat-{name.split(':')[1]}", parts=100, shaded=None)


def _blocks(
    hundreds: int,
    tens: int,
    ones: int,
    added: tuple[int, int, int],
    crossed: tuple[int, int, int],
    size: float | None,
    row: int | None,
) -> tuple[tuple[int, int, int], int, int, float]:
    """The checked totals of a `base_ten` picture, its rows of flats and loose cubes per row
    (0 for the pairs), and its cube size."""
    for what, value, high in zip(
        ("hundreds", "tens", "ones"), (hundreds, tens, ones), (9, 9, 18), strict=True
    ):
        whole(value, what, 0, high)
    for what, value in zip(("hundreds", "tens", "ones"), added, strict=True):
        whole(value, f"added {what}", 0, 9)
    totals = (hundreds + added[0], tens + added[1], ones + added[2])
    whole(totals[0], "hundreds in all", 0, 9)
    whole(totals[1], "tens in all", 0, 18)
    whole(totals[2], "ones in all", 0, 18)
    for what, value, high in zip(("hundreds", "tens", "ones"), crossed, totals, strict=True):
        whole(value, f"crossed {what}", 0, high)
    if row not in (None, 5, 10):
        raise DiagramError("loose cubes stand in rows of 5 or 10")
    if row is None and (totals[2] > 9 or any(added)):
        row = 5
    flat_rows = 1 if totals[0] <= 2 else 2 if totals[0] <= 6 else 3
    if size is None:
        size = (54, 30, 20)[flat_rows - 1]  # flats fit above y = 640
    return totals, flat_rows, row or 0, size


def base_ten_width(
    tens: int,
    ones: int,
    size: float | None = None,
    hundreds: int = 0,
    added: tuple[int, int, int] = (0, 0, 0),
    row: int | None = None,
) -> float:
    """The picture width `base_ten` needs from x = 40."""
    totals, flat_rows, row, size = _blocks(hundreds, tens, ones, added, (0, 0, 0), size, row)
    gap = size * 0.7
    across = math.ceil(totals[0] / flat_rows)
    width = across * (10 * size + gap) + gap * bool(across) + totals[1] * (size + gap) + gap * 0.8
    columns = min(row, totals[2]) if row else min(2, totals[2])
    return math.ceil(width + columns * (size + gap * 0.5) + 80)


def base_ten(
    picture: Picture,
    x: float,
    bottom: float,
    tens: int,
    ones: int,
    size: float | None = None,
    hundreds: int = 0,
    added: tuple[int, int, int] = (0, 0, 0),
    crossed: tuple[int, int, int] = (0, 0, 0),
    row: int | None = None,
) -> None:
    """Base-ten blocks standing on the line y = bottom from x: `hundreds` flats of ten by ten
    cubes (in one to three rows, so each shows whole), `tens` rods of ten cubes, then `ones` loose
    cubes, all of one size. Loose cubes stand in pairs, or with `row` 5 or 10 in rows of that many
    (rows of 5 by default past nine, for carrying). `added` is (hundreds, tens, ones) of a second
    addend, in a second colour after the first of each kind. `crossed` crosses out that many of
    each kind, the last ones drawn, for taking away. Records `count` facts for each kind and
    colour (`tens`, `tens-added`...), a `crossed` fact for each crossed kind, and a `parts` fact
    for each rod and flat."""
    totals, flat_rows, row, size = _blocks(hundreds, tens, ones, added, crossed, size, row)
    drawing, clay = picture.drawing, picture.clay
    gap = size * 0.7
    marks: list[Any] = []
    across = math.ceil(totals[0] / flat_rows)
    between = round(gap)  # whole pixels, so a flat's hundred cubes measure equal
    if across and bottom - flat_rows * 10 * size - (flat_rows - 1) * between < 4:
        raise DiagramError("the flats do not fit above the bottom line: give a smaller size")
    for k in range(totals[0]):
        line, column = divmod(k, across)
        left = x + column * (10 * size + between)
        top = bottom - (flat_rows - line) * 10 * size - (flat_rows - 1 - line) * between
        second = k >= hundreds
        name = "hundreds-added" if second else "hundreds"
        flat(picture, left, top, size, f"{name}:{k + 1}", ADDED if second else CUBE)
        if k >= totals[0] - crossed[0]:
            marks += cross(left + 5 * size, top + 5 * size, 4.6 * size, size * 0.6, data_cross=name)
    if across:
        x += across * (10 * size + between) + between  # a wider space before the rods
    for rod in range(totals[1]):
        left = x + rod * (size + gap)
        top = bottom - 10 * size
        second = rod >= tens
        name = "tens-added" if second else "tens"
        colour = ADDED if second else CUBE
        drawing.append(shadow(left + size / 2 + 8, bottom + 6, size * 0.7, 10, 0.18))
        drawing.append(
            dw.Rectangle(
                left - 4,
                top - 4,
                size + 8,
                10 * size + 8,
                rx=size * 0.12,
                fill=CUBE_EDGES[ADDED] if second else "#c4824a",
                data_count=name,
            )
        )
        for k in range(10):
            drawing.append(
                cube(
                    clay,
                    left,
                    top + k * size,
                    size,
                    colour,
                    data_part=f"rod-{rod + 1}",
                    data_shaded="0",
                )
            )
        picture.fact("parts", group=f"rod-{rod + 1}", parts=10, shaded=None)
        if rod >= totals[1] - crossed[1]:
            marks += cross(
                left + size / 2,
                top + 5 * size,
                size * 0.5,  # narrow enough to stay clear of the next rod's cross
                size * 0.24,
                tall=4.6 * size,  # end to end, so the whole ten is taken and not a cube or two
                data_cross=name,
            )
    start = x + totals[1] * (size + gap) + gap * 0.8
    step = size + gap * 0.5
    for one in range(totals[2]):
        line, column = divmod(one, row or 2)
        left = start + column * step
        top = bottom - (line + 1) * step
        second = one >= ones
        name = "ones-added" if second else "ones"
        drawing.append(shadow(left + size / 2 + 6, top + size + 4, size * 0.5, 7, 0.14))
        drawing.append(cube(clay, left, top, size, ADDED if second else CUBE, data_count=name))
        if one >= totals[2] - crossed[2]:
            marks += cross(
                left + size / 2, top + size / 2, size * 0.42, size * 0.17, data_cross=name
            )
    picture.add(*marks)
    for kind, first, extra, gone in zip(
        ("hundreds", "tens", "ones"), (hundreds, tens, ones), added, crossed, strict=True
    ):
        if kind != "hundreds" or first or extra:
            picture.fact("count", group=kind, count=first)
        if extra:
            picture.fact("count", group=f"{kind}-added", count=extra)
        if gone:
            picture.fact("crossed", group=kind, count=gone)


def exchange(
    picture: Picture,
    cx: float,
    bottom: float,
    unit: str = "ten",
    reverse: bool = False,
    group: str = "exchange",
) -> None:
    """Ten for one, standing on y = bottom around cx: ten loose cubes ringed, an arrow, and one
    rod (`unit` "ten"), or ten rods ringed, an arrow and one flat (`unit` "hundred"), as in
    carrying. With `reverse` the one comes first and the arrow leads to the ten, as in borrowing.
    A picture 1200 wide fits either. Records `count` facts for the ten and the one, a `parts`
    fact for each rod or flat, and an `exchange` fact: the ring holds the ten, and the arrow runs
    from the one side to the other."""
    if unit not in ("ten", "hundred"):
        raise DiagramError("exchange a ten or a hundred")
    drawing, clay = picture.drawing, picture.clay
    size = 54 if unit == "ten" else 30
    tall = 10 * size
    if unit == "ten":
        step = size + 26
        ten_width = 2.0 * step - 26
        ten_height = 5.0 * step - 26
        one_width = float(size)
    else:
        step = size + 16
        ten_width = 10.0 * step - 16
        ten_height = float(tall)
        one_width = float(tall)
    pad, arrow = 28, 190
    total = ten_width + 2 * pad + arrow + one_width + 40
    left = round(cx - total / 2)
    ten_left = left + (one_width + 40 + arrow if reverse else 0) + pad
    one_left = left + (20 if reverse else ten_width + 2 * pad + arrow + 20)
    ten_top = bottom - (tall + ten_height) / 2

    def rod(x: float, name: str, data: str) -> None:
        drawing.append(
            dw.Rectangle(
                x - 4,
                bottom - tall - 4,
                size + 8,
                tall + 8,
                rx=size * 0.12,
                fill="#c4824a",
                data_count=data,
            )
        )
        for k in range(10):
            drawing.append(
                cube(clay, x, bottom - tall + k * size, size, data_part=name, data_shaded="0")
            )
        picture.fact("parts", group=name, parts=10, shaded=None)

    for k in range(10):
        if unit == "ten":
            line, column = divmod(k, 2)
            drawing.append(
                cube(
                    clay,
                    ten_left + column * step,
                    ten_top + line * step,
                    size,
                    data_count=f"{group}-ten",
                )
            )
        else:
            rod(ten_left + k * step, f"rod-{k + 1}", f"{group}-ten")
    if unit == "ten":
        rod(one_left, "rod-1", f"{group}-one")
    else:
        flat(picture, one_left, bottom - tall, size, f"{group}-one:1", CUBE)
    drawing.append(
        dw.Rectangle(
            ten_left - pad,
            (ten_top if unit == "ten" else bottom - tall) - pad,
            ten_width + 2 * pad,
            ten_height + 2 * pad,
            rx=50,
            fill="none",
            stroke=ARC,
            stroke_width=14,
            data_ring=group,
        )
    )
    a = left + (one_width + 50 if reverse else ten_width + 2 * pad + 30)
    b = a + arrow - 50
    y = bottom - tall / 2
    drawing.append(
        dw.Path(
            f"M{number(a)},{number(y)} L{number(b)},{number(y)}",
            stroke=ARC,
            stroke_width=30,
            stroke_linecap="round",
            data_arrow=group,
        )
    )
    drawing.append(arrow_head(b + 30, y, 1, 0, 66, data_head_of=group))
    picture.fact("count", group=f"{group}-ten", count=10)
    picture.fact("count", group=f"{group}-one", count=1)
    picture.fact("exchange", group=group, reverse=reverse)


def counters(
    picture: Picture,
    group: str,
    rows: int,
    columns: int,
    cx: float,
    cy: float,
    spacing: float = 110,
    colour: str = "#7fd3b4",
) -> None:
    """An array of clay counters, `rows` by `columns`, centred on (cx, cy). Records a `count` fact."""
    whole(rows, "rows", 1, 12)
    whole(columns, "columns", 1, 12)
    for row in range(rows):
        for column in range(columns):
            x = cx + (column - (columns - 1) / 2) * spacing
            y = cy + (row - (rows - 1) / 2) * spacing
            piece = bead(picture.clay, x, y, spacing * 0.36, colour)
            piece.append(dw.Circle(x, y, spacing * 0.36, fill="none", data_count=group))
            picture.drawing.append(piece)
    picture.fact("count", group=group, count=rows * columns)


PLATE = "#fffaf0"
PLATE_RIM = "#b9a6ee"
NEW_PLATE_RIM = "#7fd3b4"
CHOCOLATE = "#7a4a2e"
CHOCOLATE_TOP = "#9c6542"
PLATE_STEP = 340  # the distance between two plates' centres


def plates_width(count: int) -> float:
    """The picture width `plates` needs for `count` plates: one row up to four, then two rows."""
    per_row = count if count <= 4 else math.ceil(count / 2)
    return per_row * PLATE_STEP + 80


def plates(
    picture: Picture,
    group: str,
    count: int,
    each: int,
    new: int = 0,
) -> None:
    """`count` clay plates with `each` chocolates on every plate, in one row up to four plates
    and in two rows beyond, centred on the picture. The last `new` plates have a green rim, for a plate just added.
    Records a `count` fact for the plates and one for the chocolates on each plate."""
    whole(count, "plates", 1, 10)
    whole(each, "chocolates on a plate", 1, 10)
    whole(new, "new plates", 0, count)
    drawing, clay = picture.drawing, picture.clay
    per_row = count if count <= 4 else math.ceil(count / 2)
    rows = math.ceil(count / per_row)
    columns = each if each <= 4 else math.ceil(each / 2)  # two lines, like a ten-frame
    rx, ry, size = 150, 112, 46 if columns <= 4 else 38
    for index in range(count):
        row, place = divmod(index, per_row)
        in_row = min(per_row, count - row * per_row)
        cx = picture.width / 2 + (place - (in_row - 1) / 2) * PLATE_STEP
        cy = picture.height / 2 + (row - (rows - 1) / 2) * 330
        rim = NEW_PLATE_RIM if index >= count - new else PLATE_RIM
        drawing.append(shadow(cx + 14, cy + ry * 0.75, rx * 0.95, ry * 0.4, 0.2))
        dish = dw.Group(filter=clay(12, seed=20 + index, grain=0.4))
        dish.append(dw.Ellipse(cx, cy, rx, ry, fill=rim, data_count=f"{group}-plates"))
        dish.append(dw.Ellipse(cx, cy, rx * 0.8, ry * 0.8, fill=PLATE))
        drawing.append(dish)
        lines = math.ceil(each / columns)
        step = size * 1.3
        for k in range(each):
            line, column = divmod(k, columns)
            in_line = min(columns, each - line * columns)
            x = cx + (column - (in_line - 1) / 2) * step - size / 2
            y = cy + (line - (lines - 1) / 2) * step - size / 2
            piece = dw.Group(filter=clay(size * 0.18, seed=40 + k, grain=0.3))
            piece.append(dw.Rectangle(x, y, size, size, rx=size * 0.2, fill=CHOCOLATE))
            piece.append(
                dw.Rectangle(
                    x + size * 0.2,
                    y + size * 0.2,
                    size * 0.6,
                    size * 0.6,
                    rx=size * 0.12,
                    fill=CHOCOLATE_TOP,
                )
            )
            piece.append(
                dw.Rectangle(
                    x,
                    y,
                    size,
                    size,
                    rx=size * 0.2,
                    fill="none",
                    data_count=f"{group}-{index + 1}",
                )
            )
            drawing.append(piece)
        picture.fact("count", group=f"{group}-{index + 1}", count=each)
    picture.fact("count", group=f"{group}-plates", count=count)


def polygon(
    picture: Picture,
    group: str,
    cx: float,
    cy: float,
    r: float,
    sides: int,
    colour: str = "#a6dcc3",
    turn: float = 0,
) -> None:
    """A regular clay polygon with `sides` equal sides around (cx, cy). Records a `polygon` fact."""
    whole(sides, "sides", 3, 12)
    corners = [
        (
            cx + r * math.sin(math.radians(turn + 360 * k / sides)),
            cy - r * math.cos(math.radians(turn + 360 * k / sides)),
        )
        for k in range(sides)
    ]
    picture.drawing.append(shadow(cx + 12, cy + r * 0.9, r * 0.9, r * 0.14, 0.16))
    piece = dw.Group(filter=picture.clay(r * 0.08, seed=10, grain=0.5))
    piece.append(
        dw.Path(
            "M" + " L".join(f"{number(x)},{number(y)}" for x, y in corners) + " Z",
            fill=colour,
            stroke=CUT,
            stroke_width=4,
            stroke_linejoin="round",
            data_polygon=group,
        )
    )
    picture.drawing.append(piece)
    picture.fact("polygon", group=group, sides=sides, regular=True)


# ---------------------------------------------------------------------------- charts and tables

PLACE_COLOURS = {"C": "#f7b7c9", "D": "#a6dcc3", "U": "#ffe08a"}
BAR_COLOURS = ("#7fd3b4", "#b9a6ee", "#ffd86e", "#f590b0", "#8ec5f0", "#f6b26b")


def bar_chart(
    picture: Picture,
    left: float,
    bottom: float,
    values: tuple[int, ...],
    top_value: int,
    step: int,
    height: float = 520,
    bar: float = 110,
    gap: float = 60,
    group: str = "bars",
) -> None:
    """A bar chart standing on y = bottom: an upright axis from 0 to `top_value` labelled every
    `step`, then one clay bar per value, each in its own colour. Records a `bars` fact: every bar
    on the baseline, its height in proportion to its value, and each axis label at its height."""
    if not values or any(isinstance(v, bool) or not isinstance(v, int) or v < 0 for v in values):
        raise DiagramError("bar values are whole numbers from 0")
    whole(step, "step", 1, top_value)
    if top_value % step or max(values) > top_value:
        raise DiagramError("the axis runs in whole steps up to at least the largest bar")
    per_unit = height / top_value
    drawing, clay = picture.drawing, picture.clay
    axis_x = left + 70
    for value in range(0, top_value + 1, step):
        y = bottom - value * per_unit
        drawing.append(
            dw.Line(
                axis_x,
                y,
                axis_x + 30 + len(values) * (bar + gap),
                y,
                stroke="#e3dbe9",
                stroke_width=3,
            )
        )
        picture.label(left + 20, y, str(value), size=44, data_at=group, data_value=str(value))
    drawing.append(
        dw.Line(axis_x, bottom, axis_x, bottom - height - 20, stroke=INK, stroke_width=5)
    )
    for index, value in enumerate(values):
        x = axis_x + 30 + index * (bar + gap)
        piece = dw.Group(filter=clay(bar * 0.1, seed=5 + index, grain=0.5, relief=0.6))
        piece.append(
            dw.Rectangle(
                x,
                bottom - value * per_unit,
                bar,
                value * per_unit,
                fill=BAR_COLOURS[index % len(BAR_COLOURS)],
                data_bar=group,
                data_value=str(value),
            )
        )
        drawing.append(piece)
    drawing.append(
        dw.Line(
            axis_x,
            bottom,
            axis_x + 30 + len(values) * (bar + gap),
            bottom,
            stroke=INK,
            stroke_width=5,
        )
    )
    picture.fact("bars", group=group, values=list(values), axis=list(range(0, top_value + 1, step)))


def table(
    picture: Picture,
    left: float,
    top: float,
    cells: tuple[tuple[str, ...], ...],
    width: float = 170,
    height: float = 110,
    group: str = "table",
) -> None:
    """A clay grid of equal cells, each holding the number or symbol in `cells` (empty for none).
    A first row of the headings C, D, U makes a place-value table, each heading in its colour.
    Records a `parts` fact for the equal cells and a `table` fact for what each cell reads."""
    rows = len(cells)
    if not rows or any(len(row) != len(cells[0]) for row in cells):
        raise DiagramError("a table's rows all have the same number of cells")
    drawing, clay = picture.drawing, picture.clay
    board = dw.Group(filter=clay(10, seed=7, grain=0.5, relief=0.5))
    for r, row in enumerate(cells):
        for c, _ in enumerate(row):
            board.append(
                dw.Rectangle(
                    left + c * width,
                    top + r * height,
                    width,
                    height,
                    fill=PLACE_COLOURS[cells[0][c]]
                    if r == 0 and cells[0][c] in PLACE_COLOURS
                    else "#fff4dc"
                    if (r + c) % 2
                    else "#ffeccc",
                    stroke=CUT,
                    stroke_width=3,
                    data_part=group,
                    data_shaded="0",
                    data_cell=f"{r},{c}",
                )
            )
    drawing.append(board)
    for r, row in enumerate(cells):
        for c, text in enumerate(row):
            if text:
                picture.label(
                    left + (c + 0.5) * width,
                    top + (r + 0.5) * height,
                    text,
                    size=height * 0.5,
                    data_in=group,
                    data_cell=f"{r},{c}",
                    **({"data_head": group} if r == 0 and text in PLACE_COLOURS else {}),
                )
    picture.fact("parts", group=group, parts=rows * len(cells[0]), shaded=None)
    picture.fact("table", group=group, cells=[list(row) for row in cells])


# ---------------------------------------------------------------------------- number lines


# Narrower, the arcs pile up and the heads swallow them (compared on renders from 20 to 100 px).
SHORTEST_JUMP = 50


def number_line(
    picture: Picture,
    start: int,
    end: int,
    step: int = 1,
    minor: int | None = None,
    labels: int | tuple[int, ...] | None = None,
    unknown: tuple[int, ...] = (),
    jumps: Sequence[tuple[int, int] | tuple[int, int, str]] = (),
    mark: int | None = None,
    x0: float = 110,
    x1: float | None = None,
    y: float = 460,
    group: str = "line",
) -> None:
    """A number line from `start` at x0 to `end` at x1, with a long tick every `step` and a short
    one every `minor`. `labels` writes every multiple of that number (every `step` by default),
    or just the values in a tuple; the values in `unknown` read ? instead. Each jump
    (from, to) or (from, to, label) is a curved arrow above the line, its label such as "+3",
    "−10" or "?" over it. `mark` puts a dot on a starting value. Records a `scale` fact, and a
    `jumps` fact for the arrows and the dot."""
    minor = step if minor is None else minor
    for value in (start, end, step, minor):
        whole(value, "a number line's numbers", 0, 1000)
    if not start < end or not minor or step % minor or (end - start) % minor:
        raise DiagramError("the line runs in whole ticks from its start up to its end")
    ticks = list(range(start, end + 1, minor))
    picked = isinstance(labels, tuple)
    if isinstance(labels, tuple):
        written = sorted({*labels, *unknown})
    else:
        every = whole(step if labels is None else labels, "labels every", 1, 1000)
        written = sorted({v for v in ticks if v % every == 0} | set(unknown))
    ends = [value for jump in jumps for value in jump[:2]]
    if any(value not in ticks for value in [*written, *ends, *([] if mark is None else [mark])]):
        raise DiagramError("every label, jump end and mark sits on a tick")
    for leave, land, *label in jumps:
        if label and label[0] not in ("?", f"{land - leave:+d}".replace("-", "−")):
            raise DiagramError(f"the jump from {leave} to {land} is not {label[0]}")
    x1 = picture.width - x0 if x1 is None else x1
    unit = (x1 - x0) / (end - start)

    def at(value: int) -> float:
        return round(x0 + unit * (value - start), 3)

    drawing, clay = picture.drawing, picture.clay
    # A rounded bar, not a stroked line: a filter draws nothing on a box of no height.
    line = dw.Group(filter=clay(6, seed=12, grain=0.2))
    line.append(dw.Rectangle(x0 - 34, y - 7, x1 - x0 + 68, 14, rx=7, fill=INK))
    drawing.append(line)
    for value in ticks:
        long = value % step == 0
        drawing.append(
            dw.Line(
                at(value),
                y - 28,
                at(value),
                y + (34 if long else 20),
                stroke=INK,
                stroke_width=10 if long else 5,
                data_tick=group,
                data_value=str(value),
            )
        )
    # As large as the closest two labels allow.
    room = [
        (at(b) - at(a)) / (0.6 * (len(str(a)) + len(str(b))) / 2 + 0.25)
        for a, b in zip(written, written[1:], strict=False)
    ]
    size = math.floor(min([92, *room]))
    for value in written:
        hidden = value in unknown
        if hidden:
            box = max(size * 1.1, 70)
            drawing.append(
                dw.Rectangle(
                    at(value) - box / 2,
                    y + 90 - box / 2,
                    box,
                    box,
                    rx=14,
                    fill="#ffe08a",
                    stroke=CUT,
                    stroke_width=4,
                )
            )
        picture.label(
            at(value),
            y + 90,
            "?" if hidden else str(value),
            size=max(size, 64) if hidden else size,
            data_at=group,
            data_value=str(value),
            **({"data_picked": group} if picked else {}),
        )
    if mark is not None:
        drawing.append(
            dw.Circle(at(mark), y, 24, fill="#7fd3b4", stroke=INK, stroke_width=6, data_start=group)
        )
    drawn = []
    for index, jump in enumerate(jumps):
        first, last = jump[0], jump[1]
        text = jump[2] if len(jump) == 3 else None
        if first == last:
            raise DiagramError("a jump goes from one value to another")
        a, b = at(first), at(last)
        if abs(b - a) < SHORTEST_JUMP:
            raise DiagramError(
                f"the jump from {first} to {last} is {abs(b - a):.0f} px wide, too short to read:"
                f" at least {SHORTEST_JUMP} px (widen the picture or shorten the line)"
            )
        foot = y - 34
        rise = max(70, min(230, abs(b - a) * 0.5))
        middle, top = (a + b) / 2, foot - 2 * rise
        head = max(34, min(56, abs(b - a) * 0.6))
        arc = dw.Group(filter=clay(7, seed=4 + index, grain=0.2))
        arc.append(
            dw.Path(
                f"M{number(a)},{number(foot)} Q{number(middle)},{number(top)}"
                f" {number(b)},{number(foot)}",
                fill="none",
                stroke=ARC,
                stroke_width=15,
                data_jump=f"{group}:{index}",
            )
        )
        arc.append(
            arrow_head(b, foot + 8, b - middle, 2 * rise, head, data_head_of=f"{group}:{index}")
        )
        drawing.append(arc)
        if text is not None:
            # A label wider than its jump stands higher on every other jump, clear of the next.
            tight = 0.62 * len(text) * 80 > abs(b - a)
            picture.label(
                middle,
                foot - rise - (52 + 70 * (index % 2) if tight else 52),
                text,
                size=68 if tight else 80,
                data_jump_label=f"{group}:{index}",
            )
        drawn.append({"from": str(first), "to": str(last), "label": text})
    picture.fact(
        "scale",
        group=group,
        ticks=[str(value) for value in ticks],
        labels=[str(value) for value in written],
        unknown=[str(value) for value in unknown],
    )
    if drawn or mark is not None:
        picture.fact("jumps", group=group, jumps=drawn, start=None if mark is None else str(mark))


# ---------------------------------------------------------------------------- hands

SKIN = "#eeb58c"
SKIN_FOLDED = "#e5a478"
SKIN_GONE = "#f8ddc8"
SKIN_EDGE = "#9a5a3c"
SLEEVE = "#8fd6c4"
HAND_WIDTH = 440  # the room one hand takes at size 1
# Index to little finger, thumb on the left: where each starts, its width, length and lean.
FINGERS = (
    (-86, 60, 222, -5),
    (-28, 62, 250, 0),
    (31, 59, 232, 4),
    (87, 52, 182, 11),
)


def capsule(
    x0: float, y0: float, x1: float, y1: float, r0: float, r1: float
) -> list[tuple[float, float]]:
    """The outline of a finger: round ends of radius r0 and r1 joined by straight sides."""
    heading = math.atan2(y1 - y0, x1 - x0)
    points = []
    for cx, cy, r, turn in ((x1, y1, r1, -90), (x0, y0, r0, 90)):
        for step in range(13):
            angle = heading + math.radians(turn + 15 * step)
            points.append((cx + r * math.cos(angle), cy + r * math.sin(angle)))
    return points


def hands_width(count: int = 2, size: float = 1.1, sign: bool = False) -> float:
    """The picture width `hands` needs for one or two hands."""
    return math.ceil(size * (count * HAND_WIDTH + (110 if sign else 20)) + 40)


def hand(
    picture: Picture,
    cx: float,
    cy: float,
    size: float,
    side: str,
    up: int,
    gone: int,
    group: str,
) -> None:
    """One open hand seen from the palm, its thumb on the `side` side, with `up` raised fingers
    counted from the thumb, the last `gone` of them crossed out, and the others folded."""
    mirror = 1 if side == "left" else -1
    drawing, clay = picture.drawing, picture.clay

    def at(x: float, y: float) -> tuple[float, float]:
        return cx + mirror * x * size, cy + y * size

    def path(points: list[tuple[float, float]]) -> str:
        spots = (at(x, y) for x, y in points)
        return "M" + " L".join(f"{number(x)},{number(y)}" for x, y in spots) + " Z"

    def pt(x: float, y: float) -> str:
        return ",".join(number(v) for v in at(x, y))

    palm = (
        f"M{pt(-116, -84)} Q{pt(-112, -112)} {pt(-78, -108)} Q{pt(0, -126)} {pt(80, -106)}"
        f" Q{pt(116, -100)} {pt(116, -68)} Q{pt(124, 40)} {pt(92, 116)}"
        f" Q{pt(70, 150)} {pt(70, 190)} L{pt(-72, 190)} Q{pt(-72, 150)} {pt(-96, 116)}"
        f" Q{pt(-126, 76)} {pt(-118, 0)} Z"
    )
    fingers = []  # (outline, raised, taken away, the finger's line)
    for digit in range(5):
        raised = digit < up
        if digit == 0:
            if raised:
                line, radii = (-74.0, 84.0, -222.0, -52.0), (50.0, 34.0)
            else:
                line, radii = (-92.0, 74.0, 28.0, 44.0), (40.0, 32.0)
        else:
            base, width, length, lean = FINGERS[digit - 1]
            if raised:
                turn = math.radians(lean)
                line = (base, -80.0, base + length * math.sin(turn), -80 - length * math.cos(turn))
                radii = (width / 2, width * 0.44)
            else:
                line = (base * 1.0, -98.0, base * 0.9, -22.0)
                radii = (width / 2 + 1, width / 2 - 1)
        outline = capsule(*line, *radii)
        fingers.append((outline, raised, raised and digit >= up - gone, line))

    drawing.append(shadow(*at(14, 196), 120 * size, 20 * size, 0.18))
    open_parts = [path(o) for o, raised, away, _ in fingers if raised and not away]
    # One dark edge round the palm and the raised fingers, then their clay on top.
    for shape in [palm, *open_parts]:
        drawing.append(dw.Path(shape, fill=SKIN_EDGE, stroke=SKIN_EDGE, stroke_width=12 * size))
    for index, (outline, raised, away, _) in enumerate(fingers):
        if not raised:
            continue
        if away:
            drawing.append(
                dw.Path(path(outline), fill=SKIN_EDGE, stroke=SKIN_EDGE, stroke_width=9 * size)
            )
        piece = dw.Group(filter=clay(24 * size, seed=3 + index, grain=0.3, relief=0.55))
        piece.append(
            dw.Path(
                path(outline),
                fill=SKIN_GONE if away else SKIN,
                data_finger=group,
                data_digit=str(index),
            )
        )
        drawing.append(piece)
    base = dw.Group(filter=clay(34 * size, seed=9, grain=0.3, relief=0.45))
    base.append(dw.Path(palm, fill=SKIN, data_palm=group))
    drawing.append(base)

    def crease(x: float, y: float, dx: float, dy: float, bend: float = 7) -> None:
        drawing.append(
            dw.Path(
                f"M{pt(x - dx, y - dy)} Q{pt(x, y + bend)} {pt(x + dx, y + dy)}",
                fill="none",
                stroke=SKIN_EDGE,
                stroke_opacity=0.55,
                stroke_width=5 * size,
                stroke_linecap="round",
            )
        )

    crease(-26, 36, 52, -34, 22)  # the thumb's mound
    if up == 5:
        crease(10, -30, 66, -10, 16)
    for digit, (outline, raised, _, (ax, ay, bx, by)) in enumerate(fingers):
        if raised:
            # Two joint lines across a raised finger (one across the thumb).
            span = math.hypot(bx - ax, by - ay)
            ux, uy = (bx - ax) / span, (by - ay) / span
            reach = 14 if digit else 18
            for share in (0.4, 0.68) if digit else (0.66,):
                x, y = ax + ux * span * share, ay + uy * span * share
                crease(x, y, -uy * reach, ux * reach, 5)
        else:
            drawing.append(
                dw.Path(path(outline), fill=SKIN_EDGE, stroke=SKIN_EDGE, stroke_width=10 * size)
            )
            piece = dw.Group(filter=clay(22 * size, seed=3 + digit, grain=0.3, relief=0.8))
            piece.append(
                dw.Path(path(outline), fill=SKIN_FOLDED, data_finger=group, data_digit=str(digit))
            )
            drawing.append(piece)
            if digit:
                crease((ax + bx) / 2, -58, 19, 0, 9)
    wrist = dw.Group(filter=clay(16 * size, seed=15, grain=0.4))
    wrist.append(
        dw.Path(
            f"M{pt(-92, 170)} Q{pt(0, 190)} {pt(90, 170)} L{pt(98, 232)} Q{pt(0, 252)}"
            f" {pt(-100, 232)} Z",
            fill=SLEEVE,
        )
    )
    drawing.append(wrist)
    for _, _, away, (ax, ay, bx, by) in fingers:
        if away:
            x, y = at(ax + (bx - ax) * 0.68, ay + (by - ay) * 0.68)
            picture.add(*cross(x, y, 30 * size, 15 * size, data_cross=group))


def hands(
    picture: Picture,
    numbers: int | Sequence[int],
    taken: int | Sequence[int] = 0,
    sign: str | None = None,
    cx: float | None = None,
    size: float = 1.1,
    group: str = "hand",
) -> None:
    """One or two child's hands seen from the palm, thumbs outward, counting from the thumb.
    `numbers` is the fingers raised on each hand, (4, 3) for two addends or (3,) for one hand; a
    single number from 0 to 10 fills two hands as 5 + n. `taken` crosses out that many of the
    raised fingers, the last counted, to take them away (or a number per hand). `sign` + or −
    stands between two hands. Records a `fingers` fact per hand, `hand-1` and `hand-2`, and a
    `sign` fact for the sign."""
    if isinstance(numbers, int):
        whole(numbers, "fingers in all", 0, 10)
        numbers = (min(numbers, 5), max(numbers - 5, 0))
    if not 1 <= len(numbers) <= 2:
        raise DiagramError("draw one or two hands")
    for up in numbers:
        whole(up, "raised fingers on a hand", 0, 5)
    if isinstance(taken, int):
        whole(taken, "fingers taken away", 0, sum(numbers))
        rest = taken
        per_hand: list[int] = []
        for up in reversed(numbers):
            per_hand.insert(0, min(rest, up))
            rest -= per_hand[0]
        taken = tuple(per_hand)
    if len(taken) != len(numbers):
        raise DiagramError("say how many are taken away on each hand")
    for up, gone in zip(numbers, taken, strict=True):
        whole(gone, "fingers taken away on a hand", 0, up)
    if sign not in (None, "+", "−") or (sign and len(numbers) != 2):
        raise DiagramError("the sign + or − stands between two hands")
    cx = picture.width / 2 if cx is None else cx
    pitch = (HAND_WIDTH + (90 if sign else 0)) * size
    cy = picture.height / 2 + 68 * size
    for index, (up, gone) in enumerate(zip(numbers, taken, strict=True)):
        side = "left" if index == 0 else "right"
        # The thumb reaches further than the little finger, so the palm sits off centre.
        shift = 52 * size * (1 if side == "left" else -1)
        x = cx + (index - (len(numbers) - 1) / 2) * pitch + shift
        name = f"{group}-{index + 1}"
        hand(picture, x, cy, size, side, up, gone, name)
        picture.fact("fingers", group=name, side=side, raised=up, taken=gone)
    if sign:
        picture.label(cx, cy - 30 * size, sign, size=130 * size, data_sign=group)
        picture.fact("sign", group=group, sign=sign)


# ---------------------------------------------------------------------------- written columns

PLACES = ("C", "D", "U")
COLUMN = 140  # a column's width


def written_columns(
    picture: Picture,
    top: int,
    bottom: int,
    sign: str,
    result: str = "",
    carries: dict[str, str] | None = None,
    struck: dict[str, str] | None = None,
    tens: tuple[str, ...] = (),
    worked: bool = False,
    mistake: bool = False,
    cx: float | None = None,
    group: str = "sum",
) -> None:
    """A column addition (sign "+") or subtraction ("−") of numbers of 1 to 3 digits under the
    headings C D U. `result` is written from the right, one character a column: a digit, ? or a
    space for empty. `carries` puts a small carried 1 (or ?) above a column of an addition. A
    subtraction borrows (emprunt): `struck` strikes through the top digit of a column and writes
    the reduced digit above it ("" for none yet), and `tens` names the columns that received the
    ten, shown as a small 1 before the top digit. A result showing every digit needs
    `worked=True`: it says the whole result is a given step. `mistake=True` draws a pupil's wrong
    result to be spotted: a whole result that is not the right one (it implies `worked`). The
    measurement checks every other drawn digit, carry and emprunt against the arithmetic. Records
    a `columns` fact."""
    whole(top, "the top number", 0, 999)
    whole(bottom, "the bottom number", 0, 999)
    carries, struck = carries or {}, struck or {}
    if sign not in ("+", "−") or (sign == "−" and bottom > top):
        raise DiagramError("add, or take a smaller number away, with + or −")
    total = top + bottom if sign == "+" else top - bottom
    count = max(2, len(str(top)), len(str(bottom)), len(str(total)), len(result))
    if count > 3 or len(result) > count:
        raise DiagramError("columns are C, D and U")
    heads = PLACES[-count:]
    result = result.rjust(count)
    if any(c not in "0123456789? " for c in result):
        raise DiagramError("a result cell holds a digit, ? or nothing")
    if any(place not in heads for place in [*carries, *struck, *tens]):
        raise DiagramError(f"the columns here are {', '.join(heads)}")
    if (sign == "+" and (struck or tens)) or (sign == "−" and carries):
        raise DiagramError("an addition carries; a subtraction borrows, never compensates")
    if any(digit not in ("1", "?") or place == "U" for place, digit in carries.items()):
        raise DiagramError("a carry is 1 or ?, above tens or hundreds")
    for place in tens:
        if place == "C" or PLACES[PLACES.index(place) - 1] not in struck:
            raise DiagramError("a borrowed ten comes from the struck digit on its left")
    rows = [str(top).rjust(count), str(bottom).rjust(count)]
    for place, reduced in struck.items():
        digit = rows[0][heads.index(place)]
        remains = int(digit.strip() or 0) + (10 if place in tens else 0) - 1
        if digit == " " or reduced not in ("", "?", str(remains)):
            raise DiagramError(f"the struck {place} digit is reduced by one")
    needed = len(str(total))
    if mistake:
        shown = result.lstrip()
        if not shown.isdigit() or int(shown) == total:
            raise DiagramError("a mistake shows a whole result, and a wrong one")
        worked = True
    if not worked and all(c.isdigit() for c in result[-needed:]):
        raise DiagramError("a whole result is shown only as a given step: worked=True")

    drawing, clay = picture.drawing, picture.clay
    cx = picture.width / 2 if cx is None else cx
    left = cx - (count + 1) * COLUMN / 2 + COLUMN
    middles = [left + (k + 0.5) * COLUMN for k in range(count)]
    heading_y, mark_y, row_y, result_y = 80, 196, (316, 448), 602
    board = dw.Group(filter=clay(14, seed=7, grain=0.5, relief=0.4))
    board.append(
        dw.Rectangle(left - COLUMN - 16, 14, (count + 1) * COLUMN + 32, 672, rx=30, fill="#fffaf0")
    )
    for k, place in enumerate(heads):
        board.append(
            dw.Rectangle(
                middles[k] - COLUMN / 2 + 6,
                heading_y - 52,
                COLUMN - 12,
                104,
                rx=22,
                fill=PLACE_COLOURS[place],
            )
        )
    drawing.append(board)
    for k, place in enumerate(heads):
        picture.label(middles[k], heading_y, place, size=80, data_head=group)
        drawing.append(
            dw.Rectangle(
                middles[k] - 56,
                result_y - 62,
                112,
                124,
                rx=18,
                fill="#ffe08a" if result[k] == "?" else "#f4eee2",
                stroke=CUT,
                stroke_width=4,
                data_column=f"{group}:{k}",
            )
        )
        for line, text in enumerate(rows):
            if text[k] != " ":
                picture.label(
                    middles[k],
                    row_y[line],
                    text[k],
                    size=116,
                    data_given=group,
                    data_place=f"{line},{k}",
                )
        if result[k] != " ":
            # A worked result is a step like a carry; an unfinished one is checked.
            picture.label(
                middles[k],
                result_y,
                result[k],
                size=108,
                data_row=group,
                data_place=f"2,{k}",
                **{"data_step" if worked else "data_result": group},
            )
        mark = carries.get(place) or struck.get(place)
        if mark:
            picture.label(
                middles[k], mark_y, mark, size=88, colour=ARC, data_step=group, data_place=f"m,{k}"
            )
        if place in tens:
            picture.label(
                middles[k] - 50,
                row_y[0] - 30,
                "1",
                size=80,
                colour=ARC,
                data_step=group,
                data_place=f"t,{k}",
            )
        if place in struck:
            reach = 70 if place in tens else 40
            drawing.append(
                dw.Path(
                    f"M{number(middles[k] - reach)},{number(row_y[0] + 40)}"
                    f" L{number(middles[k] + 42)},{number(row_y[0] - 46)}",
                    stroke=CROSS,
                    stroke_width=13,
                    stroke_linecap="round",
                    data_strike=f"{group}:{k}",
                )
            )
    picture.label(left - COLUMN / 2, row_y[1], sign, size=116, data_given=group, data_sign=group)
    drawing.append(
        dw.Line(
            left - COLUMN + 10,
            524,
            left + count * COLUMN - 10,
            524,
            stroke=INK,
            stroke_width=12,
            stroke_linecap="round",
        )
    )
    picture.fact(
        "columns",
        group=group,
        heads=list(heads),
        sign=sign,
        rows=[list(text) for text in rows],
        result=list(result),
        carries=carries,
        struck=struck,
        tens=list(tens),
        worked=worked,
        mistake=mistake,
    )
