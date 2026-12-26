"""Les nombres 2 : chacun à sa place, question 8b."""

from clay import Picture
from diagram_shapes import number_line

ASKS = "A number line from 0 to 20 with a tick at each number, labels 0 5 10 15 20 and a green dot. Which number is at the dot?"
YEAR = "P1"
ANSWER = "12"


def draw() -> Picture:
    picture = Picture(1600)
    number_line(picture, 0, 20, step=5, minor=1, mark=12)
    return picture
