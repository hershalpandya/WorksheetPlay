"""Calcul 3 : dizaines et unités, question 10b."""

from clay import Picture
from diagram_shapes import number_line

ASKS = "A number line from 20 to 60: two jumps of +10 from 28 end on a number written ?."
YEAR = "P2"
ANSWER = "48"


def draw() -> Picture:
    picture = Picture(1600)
    number_line(picture, 20, 60, step=10, minor=1, unknown=(48,), jumps=((28, 38, "+10"), (38, 48, "+10")), labels=(20, 28, 60), mark=28)
    return picture
