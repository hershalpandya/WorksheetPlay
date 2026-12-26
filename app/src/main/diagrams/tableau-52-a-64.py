"""Les nombres 3 : jusqu’à 100, question 8b."""

from clay import Picture
from diagram_shapes import table

ASKS = "A piece of the number chart: ['52', '53', '54'] above ['62', '?', '64']. Which number is at ?"
YEAR = "P2"
ANSWER = "63"


def draw() -> Picture:
    picture = Picture(670)
    table(picture, 50, 190, (("52", "53", "54"), ("62", "?", "64")), width=190, height=170)
    return picture
