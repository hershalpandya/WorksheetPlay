"""Les nombres 3 : jusqu’à 100, question 1d."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "Base-ten blocks: 7 rods of ten and 5 loose cubes. Is this number smaller or larger than the one in the question?"
YEAR = "P2"
ANSWER = "plus petit que 83"


def draw() -> Picture:
    picture = Picture(base_ten_width(7, 5))
    base_ten(picture, 40, 640, 7, 5)
    return picture
