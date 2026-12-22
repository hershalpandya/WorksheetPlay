"""L'heure 6, question 11: ecran-10-50."""

from clay import Picture
from diagram_shapes import digital_clock

ASKS = "A digital clock reading 10:50: the child reads the hour and the minutes."
YEAR = "P3"
ANSWER = "dix heures cinquante"


def draw() -> Picture:
    picture = Picture(720, 420)
    digital_clock(picture, 360, 200, 10, 50, width=640)
    return picture
