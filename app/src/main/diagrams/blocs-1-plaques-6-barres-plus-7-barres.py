"""Calcul 5 : les centaines, question 11c."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "Base-ten blocks: 1 flats, 6 rods, 0 cubes; added (second colour) (0, 7, 0); 0 flats crossed out."
YEAR = "P3"
ANSWER = "230"


def draw() -> Picture:
    picture = Picture(base_ten_width(6, 0, hundreds=1, added=(0, 7, 0)))
    base_ten(picture, 40, 710, 6, 0, hundreds=1, added=(0, 7, 0))
    return picture
