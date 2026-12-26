"""Les nombres 6 : les suites, question 1e."""

from clay import Picture
from diagram_shapes import number_line

ASKS = "A number line from 810 to 840 with three equal jumps each labelled ?. What is the jump?"
YEAR = "P3"
ANSWER = "+ 10"


def draw() -> Picture:
    picture = Picture(1440)
    number_line(picture, 810, 840, step=10, jumps=((810, 820, "?"), (820, 830, "?"), (830, 840, "?")))
    return picture
