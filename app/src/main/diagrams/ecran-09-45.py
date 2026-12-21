"""L'heure 7, question 7: ecran-09-45."""

from clay import Picture
from diagram_shapes import digital_clock

ASKS = "A digital clock reading 9:45: the child reads the hour and the minutes."
YEAR = "P3"
ANSWER = "dix heures moins le quart"


def draw() -> Picture:
    picture = Picture(720, 420)
    digital_clock(picture, 360, 200, 9, 45, width=640)
    return picture
