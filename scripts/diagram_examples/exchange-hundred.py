"""Ten rods make one flat of a hundred."""

from clay import Picture
from diagram_shapes import exchange

ASKS = "Ten rods in a ring, an arrow, one flat of a hundred."
YEAR = "P3"
ANSWER = "100"


def draw() -> Picture:
    picture = Picture(1200)
    exchange(picture, 600, 540, unit="hundred")
    return picture
