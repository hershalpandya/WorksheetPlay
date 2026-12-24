"""Taking away with blocks: 47, take away 23."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "Base-ten blocks showing 47, with 2 rods and 3 cubes crossed out. How many are left?"
YEAR = "P2"
ANSWER = "24"


def draw() -> Picture:
    picture = Picture(base_ten_width(4, 7, row=5))
    base_ten(picture, 40, 640, 4, 7, row=5, crossed=(0, 2, 3))
    return picture
