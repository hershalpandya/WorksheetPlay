"""Les nombres 3 : jusqu’à 100, question 8e."""

from clay import Picture
from diagram_shapes import table

ASKS = "A piece of the number chart: ['71', '72', '73'] above ['81', '?', '83']. Which number is at ?"
YEAR = "P2"
ANSWER = "82"


def draw() -> Picture:
    picture = Picture(670)
    table(picture, 50, 190, (("71", "72", "73"), ("81", "?", "83")), width=190, height=170)
    return picture
