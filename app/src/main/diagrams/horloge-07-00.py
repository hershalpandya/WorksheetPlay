"""L'heure 1, question 1: horloge-07-00."""

from clay import Picture
from diagram_shapes import clay_clock

ASKS = "A clock with all 12 numbers and both hands, at 7:00."
YEAR = "P1"
ANSWER = "à droite"


def draw() -> Picture:
    picture = Picture(720)
    clay_clock(picture, 360, 360, 320, hour=7, minute=0, numbers=range(1, 13))
    return picture
