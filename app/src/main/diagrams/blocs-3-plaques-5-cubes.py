"""Calcul 5 : les centaines, question 4a."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "Base-ten blocks: 3 flats, 0 rods, 5 cubes; added (second colour) (0, 0, 0); 0 flats crossed out."
YEAR = "P3"
ANSWER = "305"


def draw() -> Picture:
    picture = Picture(base_ten_width(0, 5, hundreds=3))
    base_ten(picture, 40, 710, 0, 5, hundreds=3)
    return picture
