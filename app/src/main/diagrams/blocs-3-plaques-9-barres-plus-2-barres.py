"""Calcul 5 : les centaines, question 11e."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "Base-ten blocks: 3 flats, 9 rods, 0 cubes; added (second colour) (0, 2, 0); 0 flats crossed out."
YEAR = "P3"
ANSWER = "410"


def draw() -> Picture:
    picture = Picture(base_ten_width(9, 0, hundreds=3, added=(0, 2, 0)))
    base_ten(picture, 40, 710, 9, 0, hundreds=3, added=(0, 2, 0))
    return picture
