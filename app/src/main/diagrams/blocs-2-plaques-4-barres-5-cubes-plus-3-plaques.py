"""Calcul 5 : les centaines, question 8a."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "Base-ten blocks: 2 flats, 4 rods, 5 cubes; added (second colour) (3, 0, 0); 0 flats crossed out."
YEAR = "P3"
ANSWER = "545"


def draw() -> Picture:
    picture = Picture(base_ten_width(4, 5, hundreds=2, added=(3, 0, 0)))
    base_ten(picture, 40, 710, 4, 5, hundreds=2, added=(3, 0, 0))
    return picture
