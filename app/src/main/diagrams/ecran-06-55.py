"""L'heure 7, question 7: ecran-06-55."""

from clay import Picture
from diagram_shapes import digital_clock

ASKS = "A digital clock reading 6:55: the child reads the hour and the minutes."
YEAR = "P3"
ANSWER = "sept heures moins cinq"


def draw() -> Picture:
    picture = Picture(720, 420)
    digital_clock(picture, 360, 200, 6, 55, width=640)
    return picture
