"""Jumps of a hundred on a line from 0 to 1000."""

from clay import Picture
from diagram_shapes import number_line

ASKS = "A number line from 0 to 1000 in hundreds: a jump of +200 from 300, then +100. Where do they end?"
YEAR = "P3"
ANSWER = "600"


def draw() -> Picture:
    picture = Picture(1500)
    jumps = ((300, 500, "+200"), (500, 600, "+100"))
    number_line(picture, 0, 1000, step=100, labels=200, jumps=jumps, mark=300)
    return picture
