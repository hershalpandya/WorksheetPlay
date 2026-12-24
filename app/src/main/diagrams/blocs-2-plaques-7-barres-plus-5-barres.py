"""Calcul 5 : les centaines, question 11a."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "Base-ten blocks: 2 flats, 7 rods, 0 cubes; added (second colour) (0, 5, 0); 0 flats crossed out."
YEAR = "P3"
ANSWER = "320"


def draw() -> Picture:
    picture = Picture(base_ten_width(7, 0, hundreds=2, added=(0, 5, 0)))
    base_ten(picture, 40, 710, 7, 0, hundreds=2, added=(0, 5, 0))
    return picture
