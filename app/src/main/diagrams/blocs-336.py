"""Les nombres 5 : jusqu’à 1000, question 1e."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "Base-ten blocks: 3 flats, 3 rods, 6 cubes. Which number is shown?"
YEAR = "P3"
ANSWER = "336"


def draw() -> Picture:
    picture = Picture(base_ten_width(3, 6, hundreds=3))
    base_ten(picture, 40, 640, 3, 6, hundreds=3)
    return picture
