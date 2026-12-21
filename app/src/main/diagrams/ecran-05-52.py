"""L'heure 3, question 12: ecran-05-52."""

from clay import Picture
from diagram_shapes import digital_clock

ASKS = "A digital clock reading 5:52: the child reads the hour and the minutes."
YEAR = "P2"
ANSWER = "Il est cinq heures cinquante-deux."


def draw() -> Picture:
    picture = Picture(720, 420)
    digital_clock(picture, 360, 200, 5, 52, width=640)
    return picture
