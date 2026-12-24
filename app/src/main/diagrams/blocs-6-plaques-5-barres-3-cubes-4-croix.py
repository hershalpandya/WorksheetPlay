"""Calcul 5 : les centaines, question 9b."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "Base-ten blocks: 6 flats, 5 rods, 3 cubes; added (second colour) (0, 0, 0); 4 flats crossed out."
YEAR = "P3"
ANSWER = "253"


def draw() -> Picture:
    picture = Picture(base_ten_width(5, 3, hundreds=6))
    base_ten(picture, 40, 710, 5, 3, hundreds=6, crossed=(4, 0, 0))
    return picture
