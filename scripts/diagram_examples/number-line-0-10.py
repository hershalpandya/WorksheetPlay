"""A jump forward on a line from 0 to 10."""

from clay import Picture
from diagram_shapes import number_line

ASKS = "A number line from 0 to 10, a dot on 4, one jump of +3 forward. Where does it land?"
YEAR = "P1"
ANSWER = "7"


def draw() -> Picture:
    picture = Picture(1440)
    number_line(picture, 0, 10, jumps=((4, 7, "+3"),), mark=4)
    return picture
