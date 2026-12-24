"""Calcul 5 : les centaines, question 9c."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "Base-ten blocks: 4 flats, 3 rods, 5 cubes; added (second colour) (0, 0, 0); 2 flats crossed out."
YEAR = "P3"
ANSWER = "235"


def draw() -> Picture:
    picture = Picture(base_ten_width(3, 5, hundreds=4))
    base_ten(picture, 40, 710, 3, 5, hundreds=4, crossed=(2, 0, 0))
    return picture
