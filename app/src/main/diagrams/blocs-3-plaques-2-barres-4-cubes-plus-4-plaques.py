"""Calcul 5 : les centaines, question 8b."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "Base-ten blocks: 3 flats, 2 rods, 4 cubes; added (second colour) (4, 0, 0); 0 flats crossed out."
YEAR = "P3"
ANSWER = "724"


def draw() -> Picture:
    picture = Picture(base_ten_width(2, 4, hundreds=3, added=(4, 0, 0)))
    base_ten(picture, 40, 710, 2, 4, hundreds=3, added=(4, 0, 0))
    return picture
