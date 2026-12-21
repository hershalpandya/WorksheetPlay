"""L'heure 5, question 10: ecran-07-45."""

from clay import Picture
from diagram_shapes import digital_clock

ASKS = "A digital clock reading 7:45: the child reads the hour and the minutes."
YEAR = "P2"
ANSWER = "huit heures moins le quart"


def draw() -> Picture:
    picture = Picture(720, 420)
    digital_clock(picture, 360, 200, 7, 45, width=640)
    return picture
