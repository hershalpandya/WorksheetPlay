"""Les nombres 5 : jusqu’à 1000, question 11a."""

from clay import Picture
from diagram_shapes import number_line

ASKS = "Number line between two hundreds (long ticks, unnamed), dot on 680. Which hundred is nearest?"
YEAR = "P3"
ANSWER = "700"


def draw() -> Picture:
    picture = Picture(1440)
    number_line(picture, 600, 700, step=100, minor=10, labels=(680,), mark=680)
    return picture
