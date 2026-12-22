"""L'heure 3, question 4: ecran-11-00."""

from clay import Picture
from diagram_shapes import digital_clock

ASKS = "A digital clock reading 11:00: the child reads the hour and the minutes."
YEAR = "P2"
ANSWER = "11"


def draw() -> Picture:
    picture = Picture(720, 420)
    digital_clock(picture, 360, 200, 11, 0, width=640)
    return picture
