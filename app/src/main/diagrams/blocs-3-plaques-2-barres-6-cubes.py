"""Calcul 5 : les centaines, question 2e."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "Base-ten blocks: 3 flats, 2 rods, 6 cubes; added (second colour) (0, 0, 0); 0 flats crossed out."
YEAR = "P3"
ANSWER = "326"


def draw() -> Picture:
    picture = Picture(base_ten_width(2, 6, hundreds=3))
    base_ten(picture, 40, 710, 2, 6, hundreds=3)
    return picture
