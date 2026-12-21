"""L'heure 5, question 5: ecran-11-15."""

from clay import Picture
from diagram_shapes import digital_clock

ASKS = "A digital clock reading 11:15: the child reads the hour and the minutes."
YEAR = "P2"
ANSWER = "onze heures et quart"


def draw() -> Picture:
    picture = Picture(720, 420)
    digital_clock(picture, 360, 200, 11, 15, width=640)
    return picture
