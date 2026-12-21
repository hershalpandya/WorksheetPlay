"""L'heure 7, question 7: ecran-04-35."""

from clay import Picture
from diagram_shapes import digital_clock

ASKS = "A digital clock reading 4:35: the child reads the hour and the minutes."
YEAR = "P3"
ANSWER = "cinq heures moins vingt-cinq"


def draw() -> Picture:
    picture = Picture(720, 420)
    digital_clock(picture, 360, 200, 4, 35, width=640)
    return picture
