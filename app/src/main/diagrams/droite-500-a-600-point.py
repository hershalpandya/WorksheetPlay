"""Les nombres 5 : jusqu’à 1000, question 9b."""

from clay import Picture
from diagram_shapes import number_line

ASKS = "Number line 500 to 600, a tick every 10, ends labelled. Which number is at the green dot?"
YEAR = "P3"
ANSWER = "540"


def draw() -> Picture:
    picture = Picture(1440)
    number_line(picture, 500, 600, step=10, labels=100, mark=540)
    return picture
