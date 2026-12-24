"""Calcul 5 : les centaines, question 8d."""

from clay import Picture
from diagram_shapes import base_ten, base_ten_width

ASKS = "Base-ten blocks: 4 flats, 3 rods, 2 cubes; added (second colour) (3, 0, 0); 0 flats crossed out."
YEAR = "P3"
ANSWER = "732"


def draw() -> Picture:
    picture = Picture(base_ten_width(3, 2, hundreds=4, added=(3, 0, 0)))
    base_ten(picture, 40, 710, 3, 2, hundreds=4, added=(3, 0, 0))
    return picture
