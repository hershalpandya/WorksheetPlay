"""L'heure 3, question 12: ecran-04-25."""

from clay import Picture
from diagram_shapes import digital_clock

ASKS = "A digital clock reading 4:25: the child reads the hour and the minutes."
YEAR = "P2"
ANSWER = "Il est quatre heures vingt-cinq."


def draw() -> Picture:
    picture = Picture(720, 420)
    digital_clock(picture, 360, 200, 4, 25, width=640)
    return picture
