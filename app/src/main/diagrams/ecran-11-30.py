"""L'heure 4, question 7: ecran-11-30."""

from clay import Picture
from diagram_shapes import digital_clock

ASKS = "A digital clock reading 11:30: the child reads the hour and the minutes."
YEAR = "P2"
ANSWER = "onze heures et demie"


def draw() -> Picture:
    picture = Picture(720, 420)
    digital_clock(picture, 360, 200, 11, 30, width=640)
    return picture
