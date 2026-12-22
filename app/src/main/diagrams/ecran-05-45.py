"""L'heure 5, question 10: ecran-05-45."""

from clay import Picture
from diagram_shapes import digital_clock

ASKS = "A digital clock reading 5:45: the child reads the hour and the minutes."
YEAR = "P2"
ANSWER = "six heures moins le quart"


def draw() -> Picture:
    picture = Picture(720, 420)
    digital_clock(picture, 360, 200, 5, 45, width=640)
    return picture
