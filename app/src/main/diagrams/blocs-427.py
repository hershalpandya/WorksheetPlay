"""Les nombres 5 : jusqu’à 1000, question 1c."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "Base-ten blocks: 4 flats, 2 rods, 7 cubes. Which number is shown?"
YEAR = "P3"
ANSWER = "427"


def draw() -> Picture:
    picture = Picture(base_ten_width(2, 7, hundreds=4))
    base_ten(picture, 40, 640, 2, 7, hundreds=4)
    return picture
