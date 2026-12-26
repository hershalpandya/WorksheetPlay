"""Les nombres 5 : jusqu’à 1000, question 1b."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "Base-ten blocks: 3 flats, 6 rods, 2 cubes. Which number is shown?"
YEAR = "P3"
ANSWER = "362"


def draw() -> Picture:
    picture = Picture(base_ten_width(6, 2, hundreds=3))
    base_ten(picture, 40, 640, 6, 2, hundreds=3)
    return picture
