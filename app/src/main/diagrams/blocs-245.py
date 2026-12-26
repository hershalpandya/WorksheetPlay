"""Les nombres 5 : jusqu’à 1000, question 1a."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "Base-ten blocks: 2 flats, 4 rods, 5 cubes. Which number is shown?"
YEAR = "P3"
ANSWER = "245"


def draw() -> Picture:
    picture = Picture(base_ten_width(4, 5, hundreds=2))
    base_ten(picture, 40, 640, 4, 5, hundreds=2)
    return picture
