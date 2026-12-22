"""L'heure 3, question 5: ecran-04-50."""

from clay import Picture
from diagram_shapes import digital_clock

ASKS = "A digital clock reading 4:50: the child reads the hour and the minutes."
YEAR = "P2"
ANSWER = "50"


def draw() -> Picture:
    picture = Picture(720, 420)
    digital_clock(picture, 360, 200, 4, 50, width=640)
    return picture
