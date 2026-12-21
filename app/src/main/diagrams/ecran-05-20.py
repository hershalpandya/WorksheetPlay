"""L'heure 3, question 11: ecran-05-20."""

from clay import Picture
from diagram_shapes import digital_clock

ASKS = "A digital clock reading 5:20: the child reads the hour and the minutes."
YEAR = "P2"
ANSWER = "Il est cinq heures vingt."


def draw() -> Picture:
    picture = Picture(720, 420)
    digital_clock(picture, 360, 200, 5, 20, width=640)
    return picture
