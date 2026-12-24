"""A window of the number line: the end of the jump is asked."""

from clay import Picture
from diagram_shapes import number_line

ASKS = "A number line from 40 to 70: a jump of +8 from 52 ends on a number written ?. Which is it?"
YEAR = "P2"
ANSWER = "60"


def draw() -> Picture:
    picture = Picture(1600)
    number_line(
        picture,
        40,
        70,
        step=10,
        minor=1,
        unknown=(60,),
        jumps=((52, 60, "+8"),),
        labels=(40, 52, 70),
        mark=52,
    )
    return picture
