"""L'heure 8, question 4: ecran-19-00."""

from clay import Picture
from diagram_shapes import digital_clock

ASKS = "A digital clock reading 19:00: the child reads the hour and the minutes."
YEAR = "P3"
ANSWER = "7 heures du soir"


def draw() -> Picture:
    picture = Picture(720, 420)
    digital_clock(picture, 360, 200, 19, 0, width=640)
    return picture
