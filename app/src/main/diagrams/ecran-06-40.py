"""L'heure 6, question 11: ecran-06-40."""

from clay import Picture
from diagram_shapes import digital_clock

ASKS = "A digital clock reading 6:40: the child reads the hour and the minutes."
YEAR = "P3"
ANSWER = "six heures quarante"


def draw() -> Picture:
    picture = Picture(720, 420)
    digital_clock(picture, 360, 200, 6, 40, width=640)
    return picture
