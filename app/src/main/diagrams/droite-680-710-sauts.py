"""Les nombres 6 : les suites, question 1d."""

from clay import Picture
from diagram_shapes import number_line

ASKS = "A number line from 680 to 710 with three equal jumps each labelled ?. What is the jump?"
YEAR = "P3"
ANSWER = "+ 10"


def draw() -> Picture:
    picture = Picture(1440)
    number_line(picture, 680, 710, step=10, jumps=((680, 690, "?"), (690, 700, "?"), (700, 710, "?")))
    return picture
