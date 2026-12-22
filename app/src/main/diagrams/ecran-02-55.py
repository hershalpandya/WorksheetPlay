"""L'heure 6, question 11: ecran-02-55."""

from clay import Picture
from diagram_shapes import digital_clock

ASKS = "A digital clock reading 2:55: the child reads the hour and the minutes."
YEAR = "P3"
ANSWER = "deux heures cinquante-cinq"


def draw() -> Picture:
    picture = Picture(720, 420)
    digital_clock(picture, 360, 200, 2, 55, width=640)
    return picture
