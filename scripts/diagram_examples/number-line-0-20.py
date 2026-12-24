"""Two jumps back on a line from 0 to 20, over ten."""

from clay import Picture
from diagram_shapes import number_line

ASKS = "A number line from 0 to 20: from 14 a jump of −4 back to 10, then a jump of −2. Where does it end?"
YEAR = "P2"
ANSWER = "8"


def draw() -> Picture:
    picture = Picture(1600)
    number_line(picture, 0, 20, jumps=((14, 10, "−4"), (10, 8, "−2")), mark=14)
    return picture
