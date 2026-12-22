"""L'heure 1, question 4: horloge-10-00."""

from clay import Picture
from diagram_shapes import clay_clock

ASKS = "A clock with all 12 numbers and both hands, at 10:00."
YEAR = "P1"
ANSWER = "l’aiguille sur le 10"


def draw() -> Picture:
    picture = Picture(720)
    clay_clock(picture, 360, 360, 320, hour=10, minute=0, numbers=range(1, 13))
    return picture
