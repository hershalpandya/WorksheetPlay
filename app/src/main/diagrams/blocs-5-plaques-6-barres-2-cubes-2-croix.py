"""Calcul 5 : les centaines, question 12d."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "Base-ten blocks: 5 flats, 6 rods, 2 cubes; added (second colour) (0, 0, 0); 2 flats crossed out."
YEAR = "P3"
ANSWER = "362"


def draw() -> Picture:
    picture = Picture(base_ten_width(6, 2, hundreds=5))
    base_ten(picture, 40, 710, 6, 2, hundreds=5, crossed=(2, 0, 0))
    return picture
