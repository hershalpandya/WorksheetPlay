"""Calcul 5 : les centaines, question 4e."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "Base-ten blocks: 2 flats, 0 rods, 6 cubes; added (second colour) (0, 0, 0); 0 flats crossed out."
YEAR = "P3"
ANSWER = "206"


def draw() -> Picture:
    picture = Picture(base_ten_width(0, 6, hundreds=2))
    base_ten(picture, 40, 710, 0, 6, hundreds=2)
    return picture
