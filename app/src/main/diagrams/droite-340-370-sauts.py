"""Les nombres 6 : les suites, question 1a."""

from clay import Picture
from diagram_shapes import number_line

ASKS = "A number line from 340 to 370 with three equal jumps each labelled ?. What is the jump?"
YEAR = "P3"
ANSWER = "+ 10"


def draw() -> Picture:
    picture = Picture(1440)
    number_line(picture, 340, 370, step=10, jumps=((340, 350, "?"), (350, 360, "?"), (360, 370, "?")))
    return picture
