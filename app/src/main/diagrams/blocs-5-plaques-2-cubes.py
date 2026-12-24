"""Calcul 5 : les centaines, question 4d."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "Base-ten blocks: 5 flats, 0 rods, 2 cubes; added (second colour) (0, 0, 0); 0 flats crossed out."
YEAR = "P3"
ANSWER = "502"


def draw() -> Picture:
    picture = Picture(base_ten_width(0, 2, hundreds=5))
    base_ten(picture, 40, 710, 0, 2, hundreds=5)
    return picture
