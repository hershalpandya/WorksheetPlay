"""Calcul 5 : les centaines, question 9d."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "Base-ten blocks: 7 flats, 4 rods, 6 cubes; added (second colour) (0, 0, 0); 5 flats crossed out."
YEAR = "P3"
ANSWER = "246"


def draw() -> Picture:
    picture = Picture(base_ten_width(4, 6, hundreds=7))
    base_ten(picture, 40, 710, 4, 6, hundreds=7, crossed=(5, 0, 0))
    return picture
