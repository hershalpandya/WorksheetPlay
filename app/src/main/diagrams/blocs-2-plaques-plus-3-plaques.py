"""Calcul 5 : les centaines, question 7b."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "Base-ten blocks: 2 flats, 0 rods, 0 cubes; added (second colour) (3, 0, 0); 0 flats crossed out."
YEAR = "P3"
ANSWER = "500"


def draw() -> Picture:
    picture = Picture(base_ten_width(0, 0, hundreds=2, added=(3, 0, 0)))
    base_ten(picture, 40, 710, 0, 0, hundreds=2, added=(3, 0, 0))
    return picture
