"""L'heure 4, question 7: ecran-03-30."""

from clay import Picture
from diagram_shapes import digital_clock

ASKS = "A digital clock reading 3:30: the child reads the hour and the minutes."
YEAR = "P2"
ANSWER = "trois heures et demie"


def draw() -> Picture:
    picture = Picture(720, 420)
    digital_clock(picture, 360, 200, 3, 30, width=640)
    return picture
