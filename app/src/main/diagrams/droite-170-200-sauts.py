"""Les nombres 6 : les suites, question 1c."""

from clay import Picture
from diagram_shapes import number_line

ASKS = "A number line from 170 to 200 with three equal jumps each labelled ?. What is the jump?"
YEAR = "P3"
ANSWER = "+ 10"


def draw() -> Picture:
    picture = Picture(1440)
    number_line(picture, 170, 200, step=10, jumps=((170, 180, "?"), (180, 190, "?"), (190, 200, "?")))
    return picture
