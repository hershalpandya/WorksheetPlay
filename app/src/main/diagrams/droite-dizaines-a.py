"""Les nombres 3 : jusqu’à 100, question 9a."""

from clay import Picture
from diagram_shapes import number_line

ASKS = "A number line 0 to 100 with a tick each ten, only 0, 50 and 100 written. Which number is at the dot?"
YEAR = "P2"
ANSWER = "30"


def draw() -> Picture:
    picture = Picture(1600)
    number_line(picture, 0, 100, step=10, labels=(0, 50, 100), mark=30)
    return picture
