"""Les nombres 3 : jusqu’à 100, question 1e."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "Base-ten blocks: 3 rods of ten and 2 loose cubes. Is this number smaller or larger than the one in the question?"
YEAR = "P2"
ANSWER = "plus petit que 41"


def draw() -> Picture:
    picture = Picture(base_ten_width(3, 2))
    base_ten(picture, 40, 640, 3, 2)
    return picture
