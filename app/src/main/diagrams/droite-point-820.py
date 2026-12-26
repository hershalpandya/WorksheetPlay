"""Les nombres 5 : jusqu’à 1000, question 11d."""

from clay import Picture
from diagram_shapes import number_line

ASKS = "Number line between two hundreds (long ticks, unnamed), dot on 820. Which hundred is nearest?"
YEAR = "P3"
ANSWER = "800"


def draw() -> Picture:
    picture = Picture(1440)
    number_line(picture, 800, 900, step=100, minor=10, labels=(820,), mark=820)
    return picture
