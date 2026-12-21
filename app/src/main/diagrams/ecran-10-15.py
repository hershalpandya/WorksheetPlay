"""L'heure 5, question 5: ecran-10-15."""

from clay import Picture
from diagram_shapes import digital_clock

ASKS = "A digital clock reading 10:15: the child reads the hour and the minutes."
YEAR = "P2"
ANSWER = "dix heures et quart"


def draw() -> Picture:
    picture = Picture(720, 420)
    digital_clock(picture, 360, 200, 10, 15, width=640)
    return picture
