"""Calcul 5 : les centaines, question 12e."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "Base-ten blocks: 1 flats, 3 rods, 4 cubes; added (second colour) (5, 0, 0); 0 flats crossed out."
YEAR = "P3"
ANSWER = "634"


def draw() -> Picture:
    picture = Picture(base_ten_width(3, 4, hundreds=1, added=(5, 0, 0)))
    base_ten(picture, 40, 710, 3, 4, hundreds=1, added=(5, 0, 0))
    return picture
