"""Les nombres 5 : jusqu’à 1000, question 11e."""

from clay import Picture
from diagram_shapes import number_line

ASKS = "Number line between two hundreds (long ticks, unnamed), dot on 360. Which hundred is nearest?"
YEAR = "P3"
ANSWER = "400"


def draw() -> Picture:
    picture = Picture(1440)
    number_line(picture, 300, 400, step=100, minor=10, labels=(360,), mark=360)
    return picture
