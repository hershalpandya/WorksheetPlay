"""Calcul 3 : dizaines et unités, question 10d."""

from clay import Picture
from diagram_shapes import number_line

ASKS = "A number line from 30 to 70: two jumps of +10 from 39 end on a number written ?."
YEAR = "P2"
ANSWER = "59"


def draw() -> Picture:
    picture = Picture(1600)
    number_line(picture, 30, 70, step=10, minor=1, unknown=(59,), jumps=((39, 49, "+10"), (49, 59, "+10")), labels=(30, 39, 70), mark=39)
    return picture
