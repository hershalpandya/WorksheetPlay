"""Adding with carrying: 28 in one colour and 15 in another."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "Base-ten blocks: 2 rods and 8 cubes in orange, 1 rod and 5 cubes in blue. How many in all?"
YEAR = "P2"
ANSWER = "43"


def draw() -> Picture:
    picture = Picture(base_ten_width(3, 13, added=(0, 1, 5)))
    base_ten(picture, 40, 640, 2, 8, added=(0, 1, 5))
    return picture
