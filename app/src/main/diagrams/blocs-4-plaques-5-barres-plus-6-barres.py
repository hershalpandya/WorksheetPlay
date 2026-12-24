"""Calcul 5 : les centaines, question 11d."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "Base-ten blocks: 4 flats, 5 rods, 0 cubes; added (second colour) (0, 6, 0); 0 flats crossed out."
YEAR = "P3"
ANSWER = "510"


def draw() -> Picture:
    picture = Picture(base_ten_width(5, 0, hundreds=4, added=(0, 6, 0)))
    base_ten(picture, 40, 710, 5, 0, hundreds=4, added=(0, 6, 0))
    return picture
