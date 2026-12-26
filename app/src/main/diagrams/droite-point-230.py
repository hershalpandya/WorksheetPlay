"""Les nombres 5 : jusqu’à 1000, question 11b."""

from clay import Picture
from diagram_shapes import number_line

ASKS = "Number line between two hundreds (long ticks, unnamed), dot on 230. Which hundred is nearest?"
YEAR = "P3"
ANSWER = "200"


def draw() -> Picture:
    picture = Picture(1440)
    number_line(picture, 200, 300, step=100, minor=10, labels=(230,), mark=230)
    return picture
