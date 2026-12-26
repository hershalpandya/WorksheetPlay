"""Les nombres 3 : jusqu’à 100, question 1c."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "Base-ten blocks: 6 rods of ten and 4 loose cubes. Is this number smaller or larger than the one in the question?"
YEAR = "P2"
ANSWER = "plus grand que 46"


def draw() -> Picture:
    picture = Picture(base_ten_width(6, 4))
    base_ten(picture, 40, 640, 6, 4)
    return picture
