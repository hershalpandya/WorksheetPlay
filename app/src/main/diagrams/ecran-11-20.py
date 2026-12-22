"""L'heure 3, question 11: ecran-11-20."""

from clay import Picture
from diagram_shapes import digital_clock

ASKS = "A digital clock reading 11:20: the child reads the hour and the minutes."
YEAR = "P2"
ANSWER = "Il est onze heures vingt."


def draw() -> Picture:
    picture = Picture(720, 420)
    digital_clock(picture, 360, 200, 11, 20, width=640)
    return picture
