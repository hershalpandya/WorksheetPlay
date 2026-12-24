"""Calcul 5 : les centaines, question 8e."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "Base-ten blocks: 2 flats, 1 rods, 6 cubes; added (second colour) (5, 0, 0); 0 flats crossed out."
YEAR = "P3"
ANSWER = "716"


def draw() -> Picture:
    picture = Picture(base_ten_width(1, 6, hundreds=2, added=(5, 0, 0)))
    base_ten(picture, 40, 710, 1, 6, hundreds=2, added=(5, 0, 0))
    return picture
