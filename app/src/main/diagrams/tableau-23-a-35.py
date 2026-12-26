"""Les nombres 3 : jusqu’à 100, question 8d."""

from clay import Picture
from diagram_shapes import table

ASKS = "A piece of the number chart: ['23', '24', '25'] above ['33', '?', '35']. Which number is at ?"
YEAR = "P2"
ANSWER = "34"


def draw() -> Picture:
    picture = Picture(670)
    table(picture, 50, 190, (("23", "24", "25"), ("33", "?", "35")), width=190, height=170)
    return picture
