"""Calcul 5 : les centaines, question 7c."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "Base-ten blocks: 4 flats, 0 rods, 0 cubes; added (second colour) (2, 0, 0); 0 flats crossed out."
YEAR = "P3"
ANSWER = "600"


def draw() -> Picture:
    picture = Picture(base_ten_width(0, 0, hundreds=4, added=(2, 0, 0)))
    base_ten(picture, 40, 710, 0, 0, hundreds=4, added=(2, 0, 0))
    return picture
