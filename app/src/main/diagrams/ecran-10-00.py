"""L'heure 3, question 6: ecran-10-00."""

from clay import Picture
from diagram_shapes import digital_clock

ASKS = "A digital clock reading 10:00: the child reads the hour and the minutes."
YEAR = "P2"
ANSWER = "Il est dix heures."


def draw() -> Picture:
    picture = Picture(720, 420)
    digital_clock(picture, 360, 200, 10, 0, width=640)
    return picture
