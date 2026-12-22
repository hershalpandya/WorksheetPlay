"""L'heure 5, question 5: ecran-07-15."""

from clay import Picture
from diagram_shapes import digital_clock

ASKS = "A digital clock reading 7:15: the child reads the hour and the minutes."
YEAR = "P2"
ANSWER = "sept heures et quart"


def draw() -> Picture:
    picture = Picture(720, 420)
    digital_clock(picture, 360, 200, 7, 15, width=640)
    return picture
