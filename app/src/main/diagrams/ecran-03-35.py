"""L'heure 6, question 11: ecran-03-35."""

from clay import Picture
from diagram_shapes import digital_clock

ASKS = "A digital clock reading 3:35: the child reads the hour and the minutes."
YEAR = "P3"
ANSWER = "trois heures trente-cinq"


def draw() -> Picture:
    picture = Picture(720, 420)
    digital_clock(picture, 360, 200, 3, 35, width=640)
    return picture
