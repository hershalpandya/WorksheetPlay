"""Calcul 5 : les centaines, question 1e."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "Base-ten blocks: 6 flats, 0 rods, 0 cubes; added (second colour) (0, 0, 0); 0 flats crossed out."
YEAR = "P3"
ANSWER = "60 dizaines"


def draw() -> Picture:
    picture = Picture(base_ten_width(0, 0, hundreds=6))
    base_ten(picture, 40, 710, 0, 0, hundreds=6)
    return picture
