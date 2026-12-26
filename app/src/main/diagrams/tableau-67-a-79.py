"""Les nombres 3 : jusqu’à 100, question 8c."""

from clay import Picture
from diagram_shapes import table

ASKS = "A piece of the number chart: ['67', '68', '69'] above ['77', '?', '79']. Which number is at ?"
YEAR = "P2"
ANSWER = "78"


def draw() -> Picture:
    picture = Picture(670)
    table(picture, 50, 190, (("67", "68", "69"), ("77", "?", "79")), width=190, height=170)
    return picture
