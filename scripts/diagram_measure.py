"""Measure a drawn diagram against the facts it records.

Each fact names elements by their `data-` marks; its measurer reads those elements' coordinates
or renders them flat and counts pixels. Nothing here trusts the program's numbers: a fact says
what must be true, and the measurement checks the drawing. Every picture's labels are checked too.
"""

import math
import re
import xml.etree.ElementTree as ET
from collections.abc import Callable
from fractions import Fraction
from functools import lru_cache
from typing import Any

from clay import FONT_FAMILY, raster
from diagram_shapes import SATURN_RING, TRUE_RADIUS

Report = list[str]
SHAPE_ATTRIBUTES = ("d", "x", "y", "width", "height", "rx", "ry", "cx", "cy", "r", "points")
# Digits and the few symbols a label may hold: words belong in the prompt, read aloud.
LABEL = re.compile(r"[0-9 ,./:+\-−×÷=<>?½¼¾]+")


def marked(root: ET.Element, attribute: str, value: str | None = None) -> list[ET.Element]:
    return [
        element
        for element in root.iter()
        if element.get(attribute) is not None and (value is None or element.get(attribute) == value)
    ]


def numbers_in(text: str) -> list[float]:
    values = [float(v) for v in re.findall(r"-?\d*\.?\d+(?:e-?\d+)?", text)]
    if not all(math.isfinite(v) for v in values):
        raise ValueError(text)
    return values


def line_ends(element: ET.Element) -> tuple[float, float, float, float]:
    """The two ends of a straight line drawn as `M x,y L x,y`."""
    values = numbers_in(element.get("d", ""))
    if len(values) != 4:
        raise ValueError(f"not one straight line: {element.get('d')!r}")
    return values[0], values[1], values[2], values[3]


def flat_colour(index: int) -> tuple[int, int, int]:
    """A distinct opaque colour for each of up to 200 shapes."""
    return 20 + index, 250 - index, 128


@lru_cache(maxsize=4096)
def pixels(svg: str, scale: float) -> dict[tuple[int, int, int], int]:
    """How many pixels of each colour the drawing has. The same flat drawing is asked for again
    and again, mostly by tests that change one mark, and always renders the same."""
    flat = raster(svg, scale).convert("RGB")
    return {colour: count for count, colour in flat.getcolors(flat.width * flat.height)}


class Areas:
    """Renders marked shapes flat, each in its own colour and with its ancestors' transforms, in
    document order, without smoothing, and counts each shape's pixels."""

    def __init__(self, root: ET.Element) -> None:
        self.root = root
        self.parents = {child: parent for parent in root.iter() for child in parent}

    def wrapped(self, element: ET.Element, colour: tuple[int, int, int]) -> str:
        tag = element.tag.split("}")[-1]
        shape = " ".join(
            f'{key}="{element.get(key)}"'
            for key in SHAPE_ATTRIBUTES
            if element.get(key) is not None
        )
        own = element.get("transform")
        text = f'<{tag} {shape} fill="rgb{colour}"{f' transform="{own}"' if own else ""}/>'
        parent = self.parents.get(element)
        while parent is not None and parent is not self.root:
            if parent.get("transform"):
                text = f'<g transform="{parent.get("transform")}">{text}</g>'
            parent = self.parents.get(parent)
        return text

    def visible(self, elements: list[ET.Element], scale: float = 2) -> list[int]:
        """Each element's visible pixels when all of them are drawn together."""
        body = "".join(self.wrapped(e, flat_colour(i)) for i, e in enumerate(elements))
        svg = (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.root.get("width")}"'
            f' height="{self.root.get("height")}" shape-rendering="crispEdges">{body}</svg>'
        )
        tally = pixels(svg, scale)
        return [tally.get(flat_colour(i), 0) for i in range(len(elements))]


def measure_parts(fact: dict[str, Any], root: ET.Element) -> Report:
    """Equal parts, and exactly the asked number shaded (when the fact asks one)."""
    group, asked, shaded_asked = fact["group"], fact["parts"], fact.get("shaded")
    parts = marked(root, "data-part", group)
    if len(parts) != asked:
        return [f"{group}: {len(parts)} parts drawn, {asked} asked"]
    areas = Areas(root).visible(parts)
    shares = [area / (sum(areas) or 1) for area in areas]
    shaded = [part.get("data-shaded") == "1" for part in parts]
    ideal = 1 / asked
    print(
        f"  {group}: {asked} parts, each {min(shares):.4f}–{max(shares):.4f} of the whole"
        f" (ideal {ideal:.4f}); {sum(shaded)} shaded"
        f" = {sum(s for s, on in zip(shares, shaded, strict=True) if on):.4f}"
    )
    problems = []
    if shaded_asked is not None and sum(shaded) != shaded_asked:
        problems.append(f"{group}: {sum(shaded)} parts shaded, {shaded_asked} asked")
    if not all(abs(share - ideal) <= 0.01 * ideal for share in shares):
        problems.append(f"{group}: parts are not equal: {[round(s, 4) for s in shares]}")
    return problems


def measure_count(fact: dict[str, Any], root: ET.Element) -> Report:
    """The asked number of things, none of them more than a third hidden by another."""
    group, asked = fact["group"], fact["count"]
    things = marked(root, "data-count", group)
    if len(things) != asked:
        return [f"{group}: {len(things)} drawn, {asked} asked"]
    areas = Areas(root)
    together = areas.visible(things)
    alone = [areas.visible([thing])[0] for thing in things]
    shown = [t / (a or 1) for t, a in zip(together, alone, strict=True)]
    print(f"  {group}: {asked} drawn, the least visible shows {min(shown, default=1):.0%}")
    if any(share < 2 / 3 for share in shown):
        return [f"{group}: one is mostly hidden ({min(shown):.0%} shows)"]
    return []


def direction(x1: float, y1: float, x2: float, y2: float) -> float:
    """Degrees anticlockwise from the right, on screen (y down)."""
    return math.degrees(math.atan2(-(y2 - y1), x2 - x1))


def measure_angle(fact: dict[str, Any], root: ET.Element) -> Report:
    group = fact["group"]
    rays = [marked(root, "data-ray", f"{group}:{n}") for n in (1, 2)]
    if any(len(ray) != 1 for ray in rays):
        return [f"{group}: expected two rays"]
    ends = [line_ends(ray[0]) for ray in rays]
    if ends[0][:2] != ends[1][:2]:
        return [f"{group}: the rays do not start at the same corner"]
    measured = (direction(*ends[1]) - direction(*ends[0])) % 360
    print(f"  {group}: the rays make {measured:.4f}° (asked {fact['degrees']}°)")
    if abs(measured - fact["degrees"]) > 0.01:
        return [f"{group}: the angle is {measured:.4f}°, asked {fact['degrees']}°"]
    return []


def measure_clock(fact: dict[str, Any], root: ET.Element) -> Report:
    """Both hands (or the hour hand alone, when the fact says so) start at the dial's centre and
    point where hour:minute puts them, the hour hand moving on between numbers as the minutes
    pass; the minute hand is the longer."""
    group, hour, minute = fact["group"], fact["hour"], fact["minute"]
    names = ("hour",) if fact.get("hands") == "hour" else ("hour", "minute")
    dials = marked(root, "data-dial", group)
    hands = {name: marked(root, "data-hand", f"{group}:{name}") for name in ("hour", "minute")}
    if len(dials) != 1 or any(len(hands[name]) != 1 for name in names):
        return [f"{group}: expected one dial and the {' and '.join(names)} hand"]
    if len(names) == 1 and hands["minute"]:
        return [f"{group}: a minute hand is drawn on an hour-hand-only clock"]
    cx, cy = float(dials[0].get("cx", 0)), float(dials[0].get("cy", 0))
    problems = []
    lengths = {}
    asked = {"hour": (hour % 12) * 30 + minute * 0.5, "minute": minute * 6.0}
    for name in names:
        (element,) = hands[name]
        x1, y1, x2, y2 = line_ends(element)
        if abs(x1 - cx) > 0.01 or abs(y1 - cy) > 0.01:
            problems.append(f"{group}: the {name} hand does not start at the centre")
        clockwise = (90 - direction(x1, y1, x2, y2)) % 360
        lengths[name] = math.hypot(x2 - x1, y2 - y1)
        print(f"  {group}: {name} hand at {clockwise:.3f}° from 12 (asked {asked[name]:g}°)")
        off = abs((clockwise - asked[name] + 180) % 360 - 180)
        if off > 0.05:
            problems.append(f"{group}: the {name} hand is {off:.2f}° off")
    if len(names) == 2 and lengths["minute"] <= lengths["hour"] * 1.2:
        problems.append(f"{group}: the minute hand is not clearly longer than the hour hand")
    return problems


def measure_minutes(fact: dict[str, Any], root: ET.Element) -> Report:
    """One tick for each minute, every 6° round the dial's centre, all upright to the rim."""
    group, asked = fact["group"], fact["ticks"]
    dials = marked(root, "data-dial", group)
    ticks = marked(root, "data-minute-tick", group)
    if len(dials) != 1 or len(ticks) != asked:
        return [f"{group}: {len(ticks)} minute ticks drawn, {asked} asked"]
    cx, cy = float(dials[0].get("cx", 0)), float(dials[0].get("cy", 0))
    angles = []
    for tick in ticks:
        x1, y1, x2, y2 = line_ends(tick)
        # A tick lies along a radius: its two ends are in the same direction from the centre.
        a, b = (math.atan2(y - cy, x - cx) for x, y in ((x1, y1), (x2, y2)))
        if abs((a - b + math.pi) % (2 * math.pi) - math.pi) > 0.001:
            return [f"{group}: a minute tick does not lie along a radius"]
        angles.append((90 + math.degrees(a)) % 360)
    found = sorted(round(angle / 6) % 60 for angle in angles)
    worst = max(abs(angle / 6 - round(angle / 6)) * 6 for angle in angles)
    print(f"  {group}: {len(ticks)} minute ticks, furthest from its minute {worst:.3f}°")
    if found != list(range(asked)) or worst > 0.05:
        return [f"{group}: minute ticks are not one for each minute, every 6°"]
    return []


def measure_tags(fact: dict[str, Any], root: ET.Element) -> Report:
    """Each clock has its tag: written as asked, centred under its own clock and nearer to it
    than to any other."""
    problems = []
    dials = {}
    for name in fact["clocks"]:
        found = marked(root, "data-dial", name)
        if len(found) != 1:
            return [f"{name}: expected one clock"]
        dials[name] = (
            float(found[0].get("cx", 0)),
            float(found[0].get("cy", 0)),
            float(found[0].get("r", 0)),
        )
    for name, written in zip(fact["clocks"], fact["tags"], strict=True):
        tags = marked(root, "data-tag", name)
        if len(tags) != 1:
            problems.append(f"{name}: {len(tags)} tags drawn, 1 asked")
            continue
        read = "".join(tags[0].itertext()).strip()
        x, y = float(tags[0].get("x", 0)), float(tags[0].get("y", 0))
        cx, cy, r = dials[name]
        nearest = min(dials, key=lambda other: math.dist((x, y), dials[other][:2]))
        print(f"  {name}: tag {read} {x - cx:+.2f} px across and {y - cy - r:.0f} px below")
        if read != written:
            problems.append(f"{name}: the tag reads {read!r}, asked {written!r}")
        if abs(x - cx) > 0.01 or y <= cy + r:
            problems.append(f"{name}: the tag is not centred under its clock")
        if nearest != name:
            problems.append(f"{name}: the tag is nearer to {nearest}")
    if len(set(fact["tags"])) != len(fact["tags"]):
        problems.append(f"{fact['group']}: two clocks share a tag")
    return problems


# Andika's digits and colon are at most this wide, in ems.
DIGIT_EM = 0.62


def measure_digital(fact: dict[str, Any], root: ET.Element) -> Report:
    """The display reads hh:mm of the stated time, inside its screen."""
    group = fact["group"]
    reads, screens = marked(root, "data-reads", group), marked(root, "data-screen", group)
    if len(reads) != 1 or len(screens) != 1:
        return [f"{group}: expected one display and one screen"]
    shown = "".join(reads[0].itertext()).strip()
    asked = f"{fact['hour']}:{fact['minute']:02d}"
    problems = []
    print(f"  {group}: the display reads {shown} (asked {asked})")
    if shown != asked:
        problems.append(f"{group}: the display reads {shown!r}, asked {asked!r}")
    x, y, size = (float(reads[0].get(key, 0)) for key in ("x", "y", "font-size"))
    left, top = float(screens[0].get("x", 0)), float(screens[0].get("y", 0))
    wide, high = float(screens[0].get("width", 0)), float(screens[0].get("height", 0))
    if (
        abs(x - (left + wide / 2)) > 0.5
        or abs(y - (top + high / 2)) > 0.5
        or len(shown) * size * DIGIT_EM > wide * 0.95
        or size > high
    ):
        problems.append(f"{group}: the display does not fit centred in its screen")
    return problems


def measure_scale(fact: dict[str, Any], root: ET.Element) -> Report:
    """Ticks at the asked values, evenly spaced by value along a straight line, and each label
    under the tick of its value."""
    group = fact["group"]
    ticks = {t.get("data-value", ""): line_ends(t) for t in marked(root, "data-tick", group)}
    if sorted(ticks, key=Fraction) != fact["ticks"] or len(ticks) != len(fact["ticks"]):
        return [f"{group}: ticks drawn at {sorted(ticks)}, asked {fact['ticks']}"]
    values = [Fraction(v) for v in fact["ticks"]]
    xs = [ticks[v][0] for v in fact["ticks"]]
    problems = []
    if (
        any(abs(t[0] - t[2]) > 0.01 for t in ticks.values())
        or len({t[1] for t in ticks.values()}) != 1
    ):
        problems.append(f"{group}: ticks are not upright from one straight edge")
    first, last = values[0], values[-1]
    per_unit = (xs[-1] - xs[0]) / float(last - first)
    worst = max(
        abs(x - (xs[0] + per_unit * float(v - first))) for v, x in zip(values, xs, strict=True)
    )
    print(
        f"  {group}: {len(values)} ticks from {first} to {last}, {per_unit:.2f} px per unit;"
        f" furthest from even spacing {worst:.3f} px"
    )
    if per_unit <= 0 or worst > 0.05:
        problems.append(f"{group}: ticks are not evenly spaced ({worst:.3f} px off)")
    labels = {label.get("data-value", ""): label for label in marked(root, "data-at", group)}
    unknown = fact.get("unknown", [])
    if sorted(labels, key=Fraction) != sorted(fact["labels"], key=Fraction):
        problems.append(f"{group}: labels {sorted(labels)}, asked {fact['labels']}")
    for value, label in labels.items():
        if value in ticks and abs(float(label.get("x", 0)) - ticks[value][0]) > 0.01:
            problems.append(f"{group}: the label {value} is not under its tick")
        if (label.text or "").strip() != ("?" if value in unknown else value):
            problems.append(f"{group}: the label at {value} reads {label.text!r}")
    return problems


def measure_orbits(fact: dict[str, Any], root: ET.Element) -> Report:
    problems: Report = []
    width, height = float(root.get("width", 0)), float(root.get("height", 0))
    suns = marked(root, "data-sun")
    orbits = {o.get("data-orbit"): o for o in marked(root, "data-orbit")}
    balls = {b.get("data-planet"): b for b in marked(root, "data-planet")}
    if len(suns) != 1:
        return ["expected one Sun"]
    sx, sy = float(suns[0].get("cx", 0)), float(suns[0].get("cy", 0))
    asked = fact["planets"]
    if list(balls) != asked or set(orbits) != set(asked):
        return [f"planets drawn {list(balls)} and orbits {list(orbits)}, asked {asked}"]
    sizes = {}
    for name in asked:
        orbit, ball = orbits[name], balls[name]
        ox, oy = float(orbit.get("cx", 0)), float(orbit.get("cy", 0))
        rx, ry = float(orbit.get("rx", 0)), float(orbit.get("ry", 0))
        x, y, r = (float(ball.get(key, 0)) for key in ("cx", "cy", "r"))
        sizes[name] = r
        if abs(ox - sx) > 0.01 or abs(oy - sy) > 0.01:
            problems.append(f"{name}'s orbit is not centred on the Sun")
        on_orbit = ((x - ox) / rx) ** 2 + ((y - oy) / ry) ** 2
        if abs(on_orbit - 1) > 0.005:
            problems.append(f"{name} is not on its orbit ({on_orbit:.4f})")
        reach = r * SATURN_RING if name == "saturn" else r
        if x - reach < 0 or x + reach > width or y - r < 0 or y + r > height:
            problems.append(f"{name} does not fit in the picture")
    by_orbit = sorted(asked, key=lambda name: float(orbits[name].get("rx", 0)))
    if by_orbit != asked:
        problems.append(f"orbits are in the order {by_orbit}")
    by_size = sorted(asked, key=lambda name: -sizes[name])
    true_size = sorted(asked, key=lambda name: -TRUE_RADIUS[name])
    if by_size != true_size:
        problems.append(f"sizes are in the order {by_size}, true order {true_size}")
    for first, second in zip(asked, asked[1:], strict=False):
        gap = float(balls[second].get("cx", 0)) - float(balls[first].get("cx", 0))
        reach = sum(sizes[n] * (SATURN_RING if n == "saturn" else 1) for n in (first, second))
        if gap < reach * 0.9:
            problems.append(f"{first} and {second} overlap")
    print(
        f"  {len(asked)} orbits, concentric on the Sun; order from the Sun: {', '.join(by_orbit)}"
    )
    print(f"  drawn radii, largest first: {', '.join(f'{n} {sizes[n]:g}' for n in by_size)}")
    return problems


def measure_body(fact: dict[str, Any], root: ET.Element) -> Report:
    name = fact["name"]
    found = marked(root, "data-sun") if name == "sun" else marked(root, "data-planet", name)
    others = [
        p.get("data-planet") for p in marked(root, "data-planet") if p.get("data-planet") != name
    ]
    print(f"  one body: {name}")
    if len(found) != 1 or others:
        return [f"expected {name} alone, found {len(found)} and {others}"]
    return []


def measure_polygon(fact: dict[str, Any], root: ET.Element) -> Report:
    group = fact["group"]
    shapes = marked(root, "data-polygon", group)
    if len(shapes) != 1:
        return [f"{group}: expected one polygon"]
    values = numbers_in(shapes[0].get("d", ""))
    corners = list(zip(values[::2], values[1::2], strict=True))
    sides = [math.dist(a, b) for a, b in zip(corners, corners[1:] + corners[:1], strict=True)]
    print(f"  {group}: {len(corners)} corners, sides {min(sides):.2f}–{max(sides):.2f} px")
    problems = []
    if len(corners) != fact["sides"]:
        problems.append(f"{group}: {len(corners)} corners drawn, {fact['sides']} asked")
    elif fact.get("regular") and max(sides) - min(sides) > 0.01:
        problems.append(f"{group}: the sides are not equal")
    return problems


def measure_bars(fact: dict[str, Any], root: ET.Element) -> Report:
    """Every bar stands on one baseline, its height in proportion to its value, and each axis
    label sits at the height of its value."""
    group = fact["group"]
    bars = marked(root, "data-bar", group)
    drawn = [int(b.get("data-value", "-1")) for b in bars]
    if drawn != fact["values"]:
        return [f"{group}: bars drawn for {drawn}, asked {fact['values']}"]
    tops = [float(b.get("y", 0)) for b in bars]
    heights = [float(b.get("height", 0)) for b in bars]
    bottoms = {round(t + h, 3) for t, h in zip(tops, heights, strict=True)}
    problems = []
    if len(bottoms) != 1:
        problems.append(f"{group}: the bars do not share one baseline")
    bottom = bottoms.pop()
    labels = {
        int(e.get("data-value", "-1")): float(e.get("y", 0)) for e in marked(root, "data-at", group)
    }
    if sorted(labels) != fact["axis"]:
        problems.append(f"{group}: axis labels {sorted(labels)}, asked {fact['axis']}")
    top_value = max(fact["axis"])
    per_unit = (bottom - labels.get(top_value, bottom)) / top_value if top_value else 0
    worst = max(
        [abs(h - v * per_unit) for h, v in zip(heights, drawn, strict=True)]
        + [abs(bottom - y - v * per_unit) for v, y in labels.items()]
    )
    print(f"  {group}: {len(bars)} bars {drawn}, {per_unit:.2f} px per unit; worst {worst:.3f} px")
    if per_unit <= 0 or worst > 0.05:
        problems.append(f"{group}: bar heights or axis labels are off by {worst:.3f} px")
    return problems


def measure_table(fact: dict[str, Any], root: ET.Element) -> Report:
    """Each cell holds what the fact says, its label inside the cell."""
    group = fact["group"]
    cells = {e.get("data-cell"): e for e in marked(root, "data-part", group)}
    labels = {e.get("data-cell"): e for e in marked(root, "data-in", group)}
    problems = []
    for r, row in enumerate(fact["cells"]):
        for c, text in enumerate(row):
            key = f"{r},{c}"
            cell, label = cells.get(key), labels.get(key)
            if cell is None:
                problems.append(f"{group}: cell {key} is missing")
                continue
            read = "".join(label.itertext()) if label is not None else ""
            if read != text:
                problems.append(f"{group}: cell {key} reads {read!r}, asked {text!r}")
            if label is not None:
                x, y = float(label.get("x", 0)), float(label.get("y", 0))
                cx, cy = float(cell.get("x", 0)), float(cell.get("y", 0))
                if not (
                    cx < x < cx + float(cell.get("width", 0))
                    and cy < y < cy + float(cell.get("height", 0))
                ):
                    problems.append(f"{group}: the label of cell {key} is outside it")
    print(
        f"  {group}: {len(fact['cells'])} rows of {len(fact['cells'][0])} cells, contents checked"
    )
    return problems


def points_of(element: ET.Element) -> list[tuple[float, float]]:
    values = numbers_in(element.get("d", ""))
    return list(zip(values[::2], values[1::2], strict=True))


def centre(points: list[tuple[float, float]]) -> tuple[float, float]:
    """The middle of the box round the points."""
    xs, ys = [x for x, _ in points], [y for _, y in points]
    return (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2


def box(element: ET.Element) -> tuple[float, float, float, float]:
    x, y, wide, high = (float(element.get(key, 0)) for key in ("x", "y", "width", "height"))
    return x, y, x + wide, y + high


def inside(point: tuple[float, float], element: ET.Element) -> bool:
    left, top, right, bottom = box(element)
    return left < point[0] < right and top < point[1] < bottom


def one(root: ET.Element, attribute: str, value: str) -> ET.Element:
    found = marked(root, attribute, value)
    if len(found) != 1:
        raise ValueError(f"{len(found)} elements marked {attribute}={value}, not 1")
    return found[0]


def text_of(element: ET.Element) -> str:
    return "".join(element.itertext()).strip()


def measure_jumps(fact: dict[str, Any], root: ET.Element) -> Report:
    """Each arrow leaves the tick of its first value and lands, head first, on the tick of its
    second, above the line, its label over it; the starting dot sits on its tick."""
    group = fact["group"]
    ticks = {t.get("data-value", ""): line_ends(t)[0] for t in marked(root, "data-tick", group)}
    arcs = [a for a in marked(root, "data-jump") if a.get("data-jump", "").startswith(f"{group}:")]
    if len(arcs) != len(fact["jumps"]):
        return [f"{group}: {len(arcs)} jumps drawn, {len(fact['jumps'])} asked"]
    problems = []
    for index, jump in enumerate(fact["jumps"]):
        key = f"{group}:{index}"
        name = f"{group}: the jump from {jump['from']} to {jump['to']}"
        x0, y0, cx, cy, x1, y1 = numbers_in(one(root, "data-jump", key).get("d", ""))
        head = points_of(one(root, "data-head-of", key))
        tip, back = head[0], centre(head[1:])
        way = "forward" if x1 > x0 else "backward"
        print(
            f"  {name}: drawn {way}, ends {x0 - ticks[jump['from']]:+.3f} and"
            f" {x1 - ticks[jump['to']]:+.3f} px from their ticks"
        )
        if abs(x0 - ticks[jump["from"]]) > 0.5 or abs(x1 - ticks[jump["to"]]) > 0.5:
            problems.append(f"{name} does not start and land on those ticks")
        if not (cy < y0 and cy < y1):
            problems.append(f"{name} does not curve above the line")
        if abs(tip[0] - x1) > 0.5 or abs(tip[1] - y1) > 12 or back[1] >= tip[1]:
            problems.append(f"{name} has no arrow head landing at its end")
        labels = marked(root, "data-jump-label", key)
        read = text_of(labels[0]) if len(labels) == 1 else None
        if len(labels) > 1 or read != jump["label"]:
            problems.append(f"{name} reads {read!r}, asked {jump['label']!r}")
        elif labels:
            x, y = float(labels[0].get("x", 0)), float(labels[0].get("y", 0))
            if not (min(x0, x1) <= x <= max(x0, x1) and y < (y0 + cy) / 2):
                problems.append(f"{name}: its label is not above it")
    dots = marked(root, "data-start", group)
    if fact["start"] is None:
        problems += [f"{group}: a starting dot nobody asked"] if dots else []
    elif len(dots) != 1 or abs(float(dots[0].get("cx", 0)) - ticks[fact["start"]]) > 0.5:
        problems.append(f"{group}: the dot is not on {fact['start']}")
    return problems


def measure_fingers(fact: dict[str, Any], root: ET.Element) -> Report:
    """Five fingers: a raised one lies mostly off the palm and a folded one mostly on it, the
    thumb on the asked side, and each cross on its own raised finger."""
    group = fact["group"]
    palm = one(root, "data-palm", group)
    fingers = marked(root, "data-finger", group)
    if sorted(f.get("data-digit", "") for f in fingers) != list("01234"):
        return [f"{group}: {len(fingers)} fingers drawn, 5 asked"]
    areas = Areas(root)
    raised, problems = [], []
    for finger in fingers:
        alone = areas.visible([finger], 1)[0]
        off = areas.visible([finger, palm], 1)[0] / (alone or 1)
        # Drawn, a raised finger is at least 60% off the palm and a folded one at most 15%.
        if off > 0.45:
            raised.append(finger)
        elif off > 0.3:
            problems.append(f"{group}: a finger is neither raised nor folded ({off:.0%} off)")
    thumb = next(f for f in fingers if f.get("data-digit") == "0")
    others = [centre(points_of(f))[0] for f in fingers if f is not thumb]
    side = "left" if centre(points_of(thumb))[0] < sum(others) / 4 else "right"
    taken = []
    for mark in marked(root, "data-cross", group):
        x, y = centre(points_of(mark))
        hit = [f for f in raised if covers(areas, f, x, y)]
        if len(hit) != 1:
            problems.append(f"{group}: a cross is not on one raised finger")
        taken += hit
    print(f"  {group}: {len(raised)} fingers raised, {len(taken)} crossed, thumb on the {side}")
    if len(raised) != fact["raised"]:
        problems.append(f"{group}: {len(raised)} fingers raised, {fact['raised']} asked")
    if len(taken) != fact["taken"] or len(set(map(id, taken))) != len(taken):
        problems.append(f"{group}: {len(taken)} fingers crossed, {fact['taken']} asked")
    if side != fact["side"]:
        problems.append(f"{group}: the thumb is on the {side}, asked {fact['side']}")
    return problems


def covers(areas: Areas, element: ET.Element, x: float, y: float) -> bool:
    """Whether the element's flat shape covers the point."""
    root = areas.root
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{root.get("width")}"'
        f' height="{root.get("height")}">{areas.wrapped(element, (0, 0, 0))}</svg>'
    )
    flat = raster(svg)
    spot = (round(x), round(y))
    on_canvas = 0 <= spot[0] < flat.width and 0 <= spot[1] < flat.height
    return on_canvas and bool(flat.getpixel(spot)[3] > 127)


def measure_crossed(fact: dict[str, Any], root: ET.Element) -> Report:
    """The asked number of blocks of one kind crossed out, one cross to a block."""
    group, asked = fact["group"], fact["count"]
    hit: list[int] = []
    problems = []
    for name in (group, f"{group}-added"):
        blocks = marked(root, "data-count", name)
        for mark in marked(root, "data-cross", name):
            spot = centre(points_of(mark))
            under = [id(b) for b in blocks if inside(spot, b)]
            if len(under) != 1:
                problems.append(f"{group}: a cross is not on one block")
            hit += under
    print(f"  {group}: {len(set(hit))} crossed out")
    if len(hit) != asked or len(set(hit)) != asked:
        problems.append(f"{group}: {len(set(hit))} crossed out, {asked} asked")
    return problems


def measure_exchange(fact: dict[str, Any], root: ET.Element) -> Report:
    """The ring holds the ten and not the one, and the arrow runs the asked way between them."""
    group = fact["group"]
    ring = one(root, "data-ring", group)
    ten = marked(root, "data-count", f"{group}-ten")
    single = one(root, "data-count", f"{group}-one")
    middles = [centre([box(e)[:2], box(e)[2:]]) for e in ten]
    held = sum(inside(m, ring) for m in middles)
    lone = centre([box(single)[:2], box(single)[2:]])
    x0, _, x1, _ = line_ends(one(root, "data-arrow", group))
    tip = points_of(one(root, "data-head-of", group))[0]
    ring_x = centre([box(ring)[:2], box(ring)[2:]])[0]
    source, target = (lone[0], ring_x) if fact["reverse"] else (ring_x, lone[0])
    print(f"  {group}: {held} in the ring; the arrow runs from {x0:g} to {tip[0]:g}")
    problems = []
    if len(ten) != 10 or held != 10 or inside(lone, ring):
        problems.append(f"{group}: the ring does not hold just the ten")
    between = min(source, target) < x0 < x1 < max(source, target)
    if not (between and x0 < tip[0] and source < target and tip[0] >= x1):
        problems.append(f"{group}: the arrow does not run from the first side to the second")
    return problems


def measure_sign(fact: dict[str, Any], root: ET.Element) -> Report:
    """One sign, reading as asked, between the two hands."""
    group = fact["group"]
    sign = one(root, "data-sign", group)
    palms = [centre(points_of(one(root, "data-palm", f"{group}-{n}")))[0] for n in (1, 2)]
    print(f"  {group}: the sign {text_of(sign)}")
    problems = []
    if text_of(sign) != fact["sign"]:
        problems.append(f"{group}: the sign reads {text_of(sign)!r}, asked {fact['sign']!r}")
    if not palms[0] < float(sign.get("x", 0)) < palms[1]:
        problems.append(f"{group}: the sign is not between the hands")
    return problems


def column_needs(sign: str, top: str, low: str) -> list[bool]:
    """For each column from the left, whether it receives a carried 1 (+), or must receive a
    borrowed ten (−). `top` and `low` are the two rows, one character a column."""
    needs = [False] * len(top)
    moved = 0
    for k in reversed(range(len(top))):
        a, b = int(top[k].strip() or 0), int(low[k].strip() or 0)
        if sign == "+":
            needs[k] = bool(moved)
            moved = (a + b + moved) // 10
        else:
            needs[k] = a - moved < b
            moved = needs[k]
    return needs


def hidden_digits(root: ET.Element) -> set[str]:
    """The right digit of every ? in the column calculations, worked out from the drawn rows."""
    digits = set()
    for sign_label in marked(root, "data-sign"):
        group = sign_label.get("data-sign")
        heads = sorted(marked(root, "data-head", group), key=lambda e: float(e.get("x", 0)))
        if not heads:
            continue
        read = {
            e.get("data-place", ""): text_of(e)
            for e in root.iter()
            if group in (e.get("data-given"), e.get("data-step"), e.get("data-result"))
        }
        sign, count = text_of(sign_label), len(heads)
        top, low = ("".join(read.get(f"{n},{k}", " ") for k in range(count)) for n in (0, 1))
        total = int(top) + int(low) if sign == "+" else int(top) - int(low)
        needs = column_needs(sign, top, low)
        for k in range(count):
            if read.get(f"2,{k}") == "?":
                digits.add(str(total).rjust(count, "0")[k])
            if read.get(f"m,{k}") == "?":
                reduced = int(top[k].strip() or 0) + 10 * needs[k] - 1
                digits.add("1" if sign == "+" else str(reduced))
    return digits


def measure_arithmetic(
    fact: dict[str, Any], read: dict[str, str], struck: list[str], total: int
) -> Report:
    """Every drawn result digit, carry and emprunt is right. A step not drawn yet is fine while
    the result digits it affects are not written. A pupil's mistake is a whole, wrong result."""
    group, heads, sign = fact["group"], fact["heads"], fact["sign"]
    count = len(heads)
    top, low, shown = (
        "".join(read.get(f"{line},{k}", " ") for k in range(count)) for line in range(3)
    )
    if fact.get("mistake"):
        if not shown.lstrip().isdigit() or int(shown) == total:
            return [f"{group}: the mistake {shown!r} is not a whole, wrong result"]
        return []
    problems = []
    right = str(total).rjust(count, "0")
    needs = column_needs(sign, top, low)
    for k, place in enumerate(heads):
        written = shown[k].isdigit()
        small, ten = read.get(f"m,{k}"), read.get(f"t,{k}")
        if written and shown[k] != right[k]:
            problems.append(f"{group}: the {place} result digit is {shown[k]}, not {right[k]}")
        if sign == "+":
            if small is not None and not (needs[k] and small in ("1", "?")):
                problems.append(f"{group}: no carried {small} goes above {place}")
            # A carry into a column with no number in it is written straight into the result.
            if written and needs[k] and small is None and (top[k] + low[k]).strip():
                problems.append(f"{group}: the {place} digit is written without its carry")
            continue
        gives = k + 1 < count and needs[k + 1]
        remains = int(top[k].strip() or 0) + 10 * (ten is not None) - 1
        if ten is not None and not (needs[k] and ten == "1" and k and heads[k - 1] in struck):
            problems.append(f"{group}: {place} receives a ten it does not borrow")
        if place in struck:
            if not gives or remains < 0:
                problems.append(f"{group}: the {place} digit has no ten to give")
            elif small not in (None, "?", str(remains)):
                problems.append(f"{group}: the struck {place} digit is {remains}, not {small}")
            if small is not None and read.get(f"t,{k + 1}") is None:
                problems.append(f"{group}: {place} is reduced but no ten is received")
        elif small is not None:
            problems.append(f"{group}: a digit above {place}, which is not struck")
        if written and needs[k] and ten is None:
            problems.append(f"{group}: the {place} digit is written without its borrowed ten")
        if written and gives and (place not in struck or small is None):
            problems.append(f"{group}: the {place} digit is written without its reduced digit")
    return problems


def measure_columns(fact: dict[str, Any], root: ET.Element) -> Report:
    """Every digit reads as asked, in its column under its heading; strikes cross the asked top
    digits; the result, carries and emprunts are right; and a result showing every digit is a
    stated worked step."""
    group, count = fact["group"], len(fact["heads"])
    heads = sorted(marked(root, "data-head", group), key=lambda e: float(e.get("x", 0)))
    if [text_of(h) for h in heads] != fact["heads"]:
        return [f"{group}: headings {[text_of(h) for h in heads]}, asked {fact['heads']}"]
    xs = [float(h.get("x", 0)) for h in heads]
    places = {
        e.get("data-place", ""): e
        for e in root.iter()
        if e.get("data-place") is not None
        and group in (e.get("data-given"), e.get("data-step"), e.get("data-result"))
    }
    asked: dict[str, str] = {}
    for k, place in enumerate(fact["heads"]):
        for line, text in enumerate([*fact["rows"], fact["result"]]):
            if text[k] != " ":
                asked[f"{line},{k}"] = text[k]
        mark = fact["carries"].get(place) or fact["struck"].get(place)
        if mark:
            asked[f"m,{k}"] = mark
        if place in fact["tens"]:
            asked[f"t,{k}"] = "1"
    read = {key: text_of(e) for key, e in places.items()}
    problems = []
    if read != asked:
        wrong = sorted(k for k in {*read, *asked} if read.get(k) != asked.get(k))
        problems.append(f"{group}: cells {wrong} do not read as asked")
    for key, element in places.items():
        at, col = key.split(",")
        x, y = float(element.get("x", 0)), float(element.get("y", 0))
        column = xs[int(col)]
        if at == "t":
            if not column - 80 < x < column - 20:
                problems.append(f"{group}: the borrowed ten is not before its digit")
        elif abs(x - column) > 0.5:
            problems.append(f"{group}: cell {key} is not in its column")
        heights = [
            float(places[f"{n},{count - 1}"].get("y", 0))
            for n in (0, 1)
            if f"{n},{count - 1}" in places
        ]
        if at == "m" and heights and y >= min(heights) - 60:
            problems.append(f"{group}: the small digit is not above its column")
    struck = []
    for k, place in enumerate(fact["heads"]):
        lines = marked(root, "data-strike", f"{group}:{k}")
        if not lines:
            continue
        struck.append(place)
        x0, y0, x1, y1 = line_ends(lines[0])
        digit = places.get(f"0,{k}")
        if digit is None:
            problems.append(f"{group}: a strike with no digit under it")
            continue
        x, y = float(digit.get("x", 0)), float(digit.get("y", 0))
        along = (x - x0) / ((x1 - x0) or 1)
        if not (0.2 < along < 0.8 and abs(y0 + along * (y1 - y0) - y) < 30):
            problems.append(f"{group}: the strike misses the {place} digit")
    if struck != [p for p in fact["heads"] if p in fact["struck"]]:
        problems.append(f"{group}: struck {struck}, asked {sorted(fact['struck'])}")
    top, low, shown = (
        "".join(read.get(f"{line},{k}", " ") for k in range(count)) for line in range(3)
    )
    total = int(top) + int(low) if fact["sign"] == "+" else int(top) - int(low)
    signs = [text_of(e) for e in marked(root, "data-sign", group)]
    if signs != [fact["sign"]]:
        problems.append(f"{group}: signs {signs}, asked {fact['sign']}")
    if not fact["worked"] and all(c.isdigit() for c in shown[-len(str(total)) :]):
        problems.append(f"{group}: the whole result is shown")
    problems += measure_arithmetic(fact, read, struck, total)
    print(
        f"  {group}: {top.strip()} {fact['sign']} {low.strip()}, result cells {shown!r},"
        f" struck {', '.join(struck) or 'none'}"
    )
    return problems


MEASURERS: dict[str, Callable[[dict[str, Any], ET.Element], Report]] = {
    "parts": measure_parts,
    "count": measure_count,
    "angle": measure_angle,
    "clock": measure_clock,
    "minutes": measure_minutes,
    "tags": measure_tags,
    "digital": measure_digital,
    "scale": measure_scale,
    "orbits": measure_orbits,
    "body": measure_body,
    "polygon": measure_polygon,
    "bars": measure_bars,
    "table": measure_table,
    "jumps": measure_jumps,
    "fingers": measure_fingers,
    "crossed": measure_crossed,
    "exchange": measure_exchange,
    "columns": measure_columns,
    "sign": measure_sign,
}


def plain(text: str) -> str:
    return re.sub(r"\s+", "", text).replace("−", "-")


def measure_labels(root: ET.Element, answer: str | None) -> Report:
    """Every label is digits or simple symbols in the bundled font (C, D or U for a column's
    heading), and none gives the answer away. A scale's labels, a clock's tags, a full dial, a
    digital display, and a column calculation's own numbers may hold it: reading them is the
    task, or they are what the question states."""
    problems = []
    texts = [element for element in root.iter() if element.tag.split("}")[-1] == "text"]
    asked = None if answer is None else plain(answer)
    # A ? shows where the answer goes, so a column's carry, emprunt or worked digit may equal the
    # answer: unless that is the very digit hidden by a ?, and not already among the numbers.
    placed = any(text_of(t) == "?" for t in texts)
    givens = {text_of(t) for t in texts if t.get("data-given") is not None}
    try:
        leaks = asked in hidden_digits(root) - givens
    except ValueError:  # unreadable columns: their fact reports them
        leaks = True
    rows: dict[str, list[ET.Element]] = {}
    for text in texts:
        content = "".join(text.itertext())
        if text.get("data-head") is not None:
            if content not in ("C", "D", "U"):
                problems.append(f"the heading {content!r} is not C, D or U")
        elif not LABEL.fullmatch(content):
            problems.append(f"the label {content!r} has more than digits and symbols")
        if text.get("font-family") != FONT_FAMILY:
            problems.append(f"the label {content!r} is not in the bundled font")
        row = text.get("data-row")
        if row is not None:
            rows.setdefault(row, []).append(text)
        # A scale's labels list every value on it, a clock's tags list every clock, a full dial
        # lists all 12 hours and a digital display is what is read: reading them is the task, so
        # they may include the answer. Labels picked one by one are free labels. A free label
        # never spells it.
        read_task = any(
            text.get(mark) is not None
            for mark in (
                "data-at",
                "data-tag",
                "data-face",
                "data-reads",
                "data-head",
                "data-given",
            )
        ) and (text.get("data-picked") is None)
        if text.get("data-step") is not None:
            read_task = placed and not leaks
        said = plain(content)
        if text.get("data-jump-label") is not None:
            said = said if said == asked else said.lstrip("+-")
        if asked is not None and not read_task and said == asked:
            problems.append(f"the label {content!r} gives the answer away")
    for cells in rows.values():
        cells.sort(key=lambda e: float(e.get("x", 0)))
        whole_row = "".join(text_of(e) for e in cells)
        if len(cells) > 1 and asked is not None and plain(whole_row) == asked:
            problems.append(f"the result row {whole_row!r} gives the answer away")
    if texts:
        print(f"  labels: {', '.join(''.join(t.itertext()) for t in texts)}")
    return problems


def measure(svg: str, facts: list[dict[str, Any]], answer: str | None) -> Report:
    """Every fact measured on the drawing, then its labels."""
    root = ET.fromstring(svg)
    problems: Report = []
    if not facts:
        problems.append("the picture records no fact to measure")
    for fact in facts:
        measurer = MEASURERS.get(fact.get("kind", ""))
        if measurer is None:
            problems.append(f"no measurer for a {fact.get('kind')!r} fact")
            continue
        try:
            problems += measurer(fact, root)
        except (KeyError, ValueError, TypeError) as error:
            problems.append(f"a {fact['kind']} fact cannot be measured: {error}")
    return problems + measure_labels(root, answer)
