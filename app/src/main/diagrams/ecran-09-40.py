"""L'heure 3, question 5: ecran-09-40."""

from clay import Picture
from diagram_shapes import digital_clock

ASKS = "A digital clock reading 9:40: the child reads the hour and the minutes."
YEAR = "P2"
ANSWER = "40"


def draw() -> Picture:
    picture = Picture(720, 420)
    digital_clock(picture, 360, 200, 9, 40, width=640)
    return picture
