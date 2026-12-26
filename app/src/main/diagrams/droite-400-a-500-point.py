"""Les nombres 5 : jusqu’à 1000, question 9e."""

from clay import Picture
from diagram_shapes import number_line

ASKS = "Number line 400 to 500, a tick every 10, ends labelled. Which number is at the green dot?"
YEAR = "P3"
ANSWER = "480"


def draw() -> Picture:
    picture = Picture(1440)
    number_line(picture, 400, 500, step=10, labels=100, mark=480)
    return picture
