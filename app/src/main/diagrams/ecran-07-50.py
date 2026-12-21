"""L'heure 7, question 7: ecran-07-50."""

from clay import Picture
from diagram_shapes import digital_clock

ASKS = "A digital clock reading 7:50: the child reads the hour and the minutes."
YEAR = "P3"
ANSWER = "huit heures moins dix"


def draw() -> Picture:
    picture = Picture(720, 420)
    digital_clock(picture, 360, 200, 7, 50, width=640)
    return picture
