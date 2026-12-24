"""Three hundreds, four tens and five ones."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "Base-ten blocks: 3 flats of a hundred, 4 rods of ten, 5 loose cubes. Which number is it?"
YEAR = "P3"
ANSWER = "345"


def draw() -> Picture:
    picture = Picture(base_ten_width(4, 5, hundreds=3))
    base_ten(picture, 40, 710, 4, 5, hundreds=3)
    return picture
