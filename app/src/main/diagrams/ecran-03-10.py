"""L'heure 3, question 5: ecran-03-10."""

from clay import Picture
from diagram_shapes import digital_clock

ASKS = "A digital clock reading 3:10: the child reads the hour and the minutes."
YEAR = "P2"
ANSWER = "10"


def draw() -> Picture:
    picture = Picture(720, 420)
    digital_clock(picture, 360, 200, 3, 10, width=640)
    return picture
