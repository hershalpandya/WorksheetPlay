"""Les nombres 6 : les suites, question 1b."""

from clay import Picture
from diagram_shapes import number_line

ASKS = "A number line from 520 to 550 with three equal jumps each labelled ?. What is the jump?"
YEAR = "P3"
ANSWER = "+ 10"


def draw() -> Picture:
    picture = Picture(1440)
    number_line(picture, 520, 550, step=10, jumps=((520, 530, "?"), (530, 540, "?"), (540, 550, "?")))
    return picture
