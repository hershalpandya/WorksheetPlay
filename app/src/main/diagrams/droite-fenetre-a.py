"""Les nombres 3 : jusqu’à 100, question 11a."""

from clay import Picture
from diagram_shapes import number_line

ASKS = "A number line from 30 to 40 with a tick each one and a dot. Which of the two tens is nearest to the dot?"
YEAR = "P2"
ANSWER = "40"


def draw() -> Picture:
    picture = Picture(1600)
    number_line(picture, 30, 40, step=10, minor=1, mark=36)
    return picture
