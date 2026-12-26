"""Les nombres 5 : jusqu’à 1000, question 9d."""

from clay import Picture
from diagram_shapes import number_line

ASKS = "Number line 700 to 800, a tick every 10, ends labelled. Which number is at the green dot?"
YEAR = "P3"
ANSWER = "730"


def draw() -> Picture:
    picture = Picture(1440)
    number_line(picture, 700, 800, step=10, labels=100, mark=730)
    return picture
