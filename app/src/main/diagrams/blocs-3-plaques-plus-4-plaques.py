"""Calcul 5 : les centaines, question 7a."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "Base-ten blocks: 3 flats, 0 rods, 0 cubes; added (second colour) (4, 0, 0); 0 flats crossed out."
YEAR = "P3"
ANSWER = "700"


def draw() -> Picture:
    picture = Picture(base_ten_width(0, 0, hundreds=3, added=(4, 0, 0)))
    base_ten(picture, 40, 710, 0, 0, hundreds=3, added=(4, 0, 0))
    return picture
