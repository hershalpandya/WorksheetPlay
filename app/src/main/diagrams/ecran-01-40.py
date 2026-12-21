"""L'heure 7, question 7: ecran-01-40."""

from clay import Picture
from diagram_shapes import digital_clock

ASKS = "A digital clock reading 1:40: the child reads the hour and the minutes."
YEAR = "P3"
ANSWER = "deux heures moins vingt"


def draw() -> Picture:
    picture = Picture(720, 420)
    digital_clock(picture, 360, 200, 1, 40, width=640)
    return picture
