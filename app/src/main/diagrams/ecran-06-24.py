"""L'heure 3, question 12: ecran-06-24."""

from clay import Picture
from diagram_shapes import digital_clock

ASKS = "A digital clock reading 6:24: the child reads the hour and the minutes."
YEAR = "P2"
ANSWER = "Il est six heures vingt-quatre."


def draw() -> Picture:
    picture = Picture(720, 420)
    digital_clock(picture, 360, 200, 6, 24, width=640)
    return picture
