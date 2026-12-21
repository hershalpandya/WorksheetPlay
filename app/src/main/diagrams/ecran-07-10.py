"""L'heure 3, question 11: ecran-07-10."""

from clay import Picture
from diagram_shapes import digital_clock

ASKS = "A digital clock reading 7:10: the child reads the hour and the minutes."
YEAR = "P2"
ANSWER = "Il est sept heures dix."


def draw() -> Picture:
    picture = Picture(720, 420)
    digital_clock(picture, 360, 200, 7, 10, width=640)
    return picture
