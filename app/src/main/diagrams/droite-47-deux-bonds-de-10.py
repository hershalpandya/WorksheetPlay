"""Calcul 3 : dizaines et unités, question 10a."""

from clay import Picture
from diagram_shapes import number_line

ASKS = "A number line from 40 to 70: two jumps of +10 from 47 end on a number written ?."
YEAR = "P2"
ANSWER = "67"


def draw() -> Picture:
    picture = Picture(1600)
    number_line(picture, 40, 70, step=10, minor=1, unknown=(67,), jumps=((47, 57, "+10"), (57, 67, "+10")), labels=(40, 47, 70), mark=47)
    return picture
