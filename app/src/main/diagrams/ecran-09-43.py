"""L'heure 3, question 12: ecran-09-43."""

from clay import Picture
from diagram_shapes import digital_clock

ASKS = "A digital clock reading 9:43: the child reads the hour and the minutes."
YEAR = "P2"
ANSWER = "Il est neuf heures quarante-trois."


def draw() -> Picture:
    picture = Picture(720, 420)
    digital_clock(picture, 360, 200, 9, 43, width=640)
    return picture
