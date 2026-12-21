"""L'heure 8, question 4: ecran-18-00."""

from clay import Picture
from diagram_shapes import digital_clock

ASKS = "A digital clock reading 18:00: the child reads the hour and the minutes."
YEAR = "P3"
ANSWER = "6 heures du soir"


def draw() -> Picture:
    picture = Picture(720, 420)
    digital_clock(picture, 360, 200, 18, 0, width=640)
    return picture
