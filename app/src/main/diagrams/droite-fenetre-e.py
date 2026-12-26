"""Les nombres 3 : jusqu’à 100, question 11e."""

from clay import Picture
from diagram_shapes import number_line

ASKS = "A number line from 20 to 30 with a tick each one and a dot. Which of the two tens is nearest to the dot?"
YEAR = "P2"
ANSWER = "30"


def draw() -> Picture:
    picture = Picture(1600)
    number_line(picture, 20, 30, step=10, minor=1, mark=28)
    return picture
