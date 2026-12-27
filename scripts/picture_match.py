#!/usr/bin/env python3
"""Tell which of several pictures a screenshot shows.

    uv run --locked python scripts/picture_match.py SCREENSHOT LEFT,TOP,RIGHT,BOTTOM PICTURE...

Prints the index of the picture inside those bounds, or ``none`` when no picture, or more than one,
fits well enough. ``play_games.py`` asks this when the forms of a question show the same words and
differ only in their picture. It runs apart because the player itself uses the standard library only.
"""

from __future__ import annotations

import sys
from collections.abc import Sequence
from pathlib import Path

from PIL import Image, ImageChops, ImageStat

Bounds = tuple[int, int, int, int]
SIZE = (64, 64)
INK = 60  # How far a pixel's strongest channel lies from the background to belong to the picture.
MOST_DIFFERENT = 25.0  # Mean difference per channel, out of 255, above which nothing fits.
CLEAR_LEAD = 1.5  # The second best picture must differ this many times more than the best.


def background_of(image: Image.Image) -> tuple[int, int, int]:
    """The colour that fills most of the panel around the picture."""
    colours = image.getcolors(image.width * image.height) or []
    colour = max(colours)[1]
    assert isinstance(colour, tuple)
    return colour[0], colour[1], colour[2]


def drawn_part(image: Image.Image, background: tuple[int, int, int]) -> Image.Image | None:
    """The picture without the empty space around it, at one size, so scale and margin don't count."""
    difference = ImageChops.difference(image, Image.new("RGB", image.size, background))
    red, green, blue = difference.split()
    strongest = ImageChops.lighter(ImageChops.lighter(red, green), blue)
    box = strongest.point([255 if value > INK else 0 for value in range(256)]).getbbox()
    return image.crop(box).resize(SIZE, Image.Resampling.BOX) if box else None


def match(screen: Image.Image, bounds: Bounds, pictures: Sequence[Image.Image]) -> int | None:
    panel = screen.convert("RGB").crop(bounds)
    background = background_of(panel)
    shown = drawn_part(panel, background)
    if shown is None:
        return None
    scores: list[tuple[float, int]] = []
    for index, picture in enumerate(pictures):
        art = picture.convert("RGBA")
        base = Image.new("RGBA", art.size, (*background, 255))
        drawn = drawn_part(Image.alpha_composite(base, art).convert("RGB"), background)
        if drawn is not None:
            means = ImageStat.Stat(ImageChops.difference(shown, drawn)).mean
            scores.append((sum(means) / len(means), index))
    scores.sort()
    if not scores or scores[0][0] > MOST_DIFFERENT:
        return None
    if len(scores) > 1 and scores[1][0] < CLEAR_LEAD * scores[0][0]:
        return None
    return scores[0][1]


def main(arguments: list[str]) -> int:
    screenshot, corners, *paths = arguments
    left, top, right, bottom = map(int, corners.split(","))
    pictures = [Image.open(Path(path)) for path in paths]
    found = match(Image.open(screenshot), (left, top, right, bottom), pictures)
    print("none" if found is None else found)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
