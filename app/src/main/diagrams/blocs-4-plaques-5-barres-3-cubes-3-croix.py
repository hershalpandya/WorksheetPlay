"""Calcul 5 : les centaines, question 12b."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "Base-ten blocks: 4 flats, 5 rods, 3 cubes; added (second colour) (0, 0, 0); 3 flats crossed out."
YEAR = "P3"
ANSWER = "153"


def draw() -> Picture:
    picture = Picture(base_ten_width(5, 3, hundreds=4))
    base_ten(picture, 40, 710, 5, 3, hundreds=4, crossed=(3, 0, 0))
    return picture
