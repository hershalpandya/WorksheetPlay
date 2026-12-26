"""Les nombres 5 : jusqu’à 1000, question 9c."""

from clay import Picture
from diagram_shapes import number_line

ASKS = "Number line 200 to 300, a tick every 10, ends labelled. Which number is at the green dot?"
YEAR = "P3"
ANSWER = "270"


def draw() -> Picture:
    picture = Picture(1440)
    number_line(picture, 200, 300, step=10, labels=100, mark=270)
    return picture
