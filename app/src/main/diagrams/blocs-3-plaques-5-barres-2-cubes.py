"""Calcul 5 : les centaines, question 2b."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "Base-ten blocks: 3 flats, 5 rods, 2 cubes; added (second colour) (0, 0, 0); 0 flats crossed out."
YEAR = "P3"
ANSWER = "352"


def draw() -> Picture:
    picture = Picture(base_ten_width(5, 2, hundreds=3))
    base_ten(picture, 40, 710, 5, 2, hundreds=3)
    return picture
