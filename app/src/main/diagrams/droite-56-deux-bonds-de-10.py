"""Calcul 3 : dizaines et unités, question 10c."""

from clay import Picture
from diagram_shapes import number_line

ASKS = "A number line from 50 to 80: two jumps of +10 from 56 end on a number written ?."
YEAR = "P2"
ANSWER = "76"


def draw() -> Picture:
    picture = Picture(1600)
    number_line(picture, 50, 80, step=10, minor=1, unknown=(76,), jumps=((56, 66, "+10"), (66, 76, "+10")), labels=(50, 56, 80), mark=56)
    return picture
