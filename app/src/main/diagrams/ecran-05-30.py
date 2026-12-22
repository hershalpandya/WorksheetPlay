"""L'heure 4, question 7: ecran-05-30."""

from clay import Picture
from diagram_shapes import digital_clock

ASKS = "A digital clock reading 5:30: the child reads the hour and the minutes."
YEAR = "P2"
ANSWER = "cinq heures et demie"


def draw() -> Picture:
    picture = Picture(720, 420)
    digital_clock(picture, 360, 200, 5, 30, width=640)
    return picture
