"""Les nombres 5 : jusqu’à 1000, question 9a."""

from clay import Picture
from diagram_shapes import number_line

ASKS = "Number line 300 to 400, a tick every 10, ends labelled. Which number is at the green dot?"
YEAR = "P3"
ANSWER = "360"


def draw() -> Picture:
    picture = Picture(1440)
    number_line(picture, 300, 400, step=10, labels=100, mark=360)
    return picture
