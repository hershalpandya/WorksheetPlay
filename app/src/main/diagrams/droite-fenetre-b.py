"""Les nombres 3 : jusqu’à 100, question 11b."""

from clay import Picture
from diagram_shapes import number_line

ASKS = "A number line from 60 to 70 with a tick each one and a dot. Which of the two tens is nearest to the dot?"
YEAR = "P2"
ANSWER = "60"


def draw() -> Picture:
    picture = Picture(1600)
    number_line(picture, 60, 70, step=10, minor=1, mark=63)
    return picture
