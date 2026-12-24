"""Which jump goes from 17 to 12?"""

from clay import Picture
from diagram_shapes import number_line

ASKS = "A number line from 10 to 20: an arrow back from 17 to 12 labelled ?. Which jump is it?"
YEAR = "P2"
ANSWER = "−5"


def draw() -> Picture:
    picture = Picture(1440)
    number_line(picture, 10, 20, jumps=((17, 12, "?"),), mark=17)
    return picture
