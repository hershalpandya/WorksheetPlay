"""Calcul 5 : les centaines, question 8c."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "Base-ten blocks: 1 flats, 5 rods, 3 cubes; added (second colour) (2, 0, 0); 0 flats crossed out."
YEAR = "P3"
ANSWER = "353"


def draw() -> Picture:
    picture = Picture(base_ten_width(5, 3, hundreds=1, added=(2, 0, 0)))
    base_ten(picture, 40, 710, 5, 3, hundreds=1, added=(2, 0, 0))
    return picture
