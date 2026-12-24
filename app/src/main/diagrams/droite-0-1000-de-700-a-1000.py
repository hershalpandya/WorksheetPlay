"""Calcul 5 : les centaines, question 10a."""

from clay import Picture
from diagram_shapes import number_line

ASKS = "A number line 0 to 1000 ticked every hundred: a dot on 700, a jump labelled ? to 1000."
YEAR = "P3"
ANSWER = "300"


def draw() -> Picture:
    picture = Picture(1600)
    number_line(picture, 0, 1000, step=100, labels=(0, 700, 1000), jumps=((700, 1000, "?"),), mark=700)
    return picture
