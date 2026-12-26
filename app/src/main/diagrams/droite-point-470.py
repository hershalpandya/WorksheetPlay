"""Les nombres 5 : jusqu’à 1000, question 11c."""

from clay import Picture
from diagram_shapes import number_line

ASKS = "Number line between two hundreds (long ticks, unnamed), dot on 470. Which hundred is nearest?"
YEAR = "P3"
ANSWER = "500"


def draw() -> Picture:
    picture = Picture(1440)
    number_line(picture, 400, 500, step=100, minor=10, labels=(470,), mark=470)
    return picture
