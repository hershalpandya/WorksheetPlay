"""Les nombres 5 : jusqu’à 1000, question 8c."""

from clay import Picture
from diagram_shapes import table

ASKS = "Chart by tens (rows add 10, columns add 100). Which number is in the ? cell?"
YEAR = "P3"
ANSWER = "720"


def draw() -> Picture:
    picture = Picture(670)
    table(picture, 50, 190, (("610", "620", "630"), ("710", "?", "730")), width=190, height=170)
    return picture
