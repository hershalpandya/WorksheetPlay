"""Les nombres 3 : jusqu’à 100, question 1a."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "Base-ten blocks: 5 rods of ten and 3 loose cubes. Is this number smaller or larger than the one in the question?"
YEAR = "P2"
ANSWER = "plus petit que 61"


def draw() -> Picture:
    picture = Picture(base_ten_width(5, 3))
    base_ten(picture, 40, 640, 5, 3)
    return picture
