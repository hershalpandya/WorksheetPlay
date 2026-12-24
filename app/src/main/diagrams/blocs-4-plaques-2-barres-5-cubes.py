"""Calcul 5 : les centaines, question 2c."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "Base-ten blocks: 4 flats, 2 rods, 5 cubes; added (second colour) (0, 0, 0); 0 flats crossed out."
YEAR = "P3"
ANSWER = "425"


def draw() -> Picture:
    picture = Picture(base_ten_width(2, 5, hundreds=4))
    base_ten(picture, 40, 710, 2, 5, hundreds=4)
    return picture
