"""L'heure 3, question 11: ecran-03-50."""

from clay import Picture
from diagram_shapes import digital_clock

ASKS = "A digital clock reading 3:50: the child reads the hour and the minutes."
YEAR = "P2"
ANSWER = "Il est trois heures cinquante."


def draw() -> Picture:
    picture = Picture(720, 420)
    digital_clock(picture, 360, 200, 3, 50, width=640)
    return picture
