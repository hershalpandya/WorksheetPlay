"""Les nombres 3 : jusqu’à 100, question 11c."""

from clay import Picture
from diagram_shapes import number_line

ASKS = "A number line from 40 to 50 with a tick each one and a dot. Which of the two tens is nearest to the dot?"
YEAR = "P2"
ANSWER = "50"


def draw() -> Picture:
    picture = Picture(1600)
    number_line(picture, 40, 50, step=10, minor=1, mark=46)
    return picture
