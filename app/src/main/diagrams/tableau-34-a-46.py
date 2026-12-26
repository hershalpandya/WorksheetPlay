"""Les nombres 3 : jusqu’à 100, question 8a."""

from clay import Picture
from diagram_shapes import table

ASKS = "A piece of the number chart: ['34', '35', '36'] above ['44', '?', '46']. Which number is at ?"
YEAR = "P2"
ANSWER = "45"


def draw() -> Picture:
    picture = Picture(670)
    table(picture, 50, 190, (("34", "35", "36"), ("44", "?", "46")), width=190, height=170)
    return picture
