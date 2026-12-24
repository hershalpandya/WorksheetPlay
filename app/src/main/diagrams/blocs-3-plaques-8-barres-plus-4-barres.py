"""Calcul 5 : les centaines, question 11b."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "Base-ten blocks: 3 flats, 8 rods, 0 cubes; added (second colour) (0, 4, 0); 0 flats crossed out."
YEAR = "P3"
ANSWER = "420"


def draw() -> Picture:
    picture = Picture(base_ten_width(8, 0, hundreds=3, added=(0, 4, 0)))
    base_ten(picture, 40, 710, 8, 0, hundreds=3, added=(0, 4, 0))
    return picture
