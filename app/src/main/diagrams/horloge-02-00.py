"""L'heure 2, question 7: horloge-02-00."""

from clay import Picture
from diagram_shapes import clay_clock

ASKS = "A clock with all 12 numbers and both hands, at 2:00."
YEAR = "P1"
ANSWER = "3"


def draw() -> Picture:
    picture = Picture(720)
    clay_clock(picture, 360, 360, 320, hour=2, minute=0, numbers=range(1, 13))
    return picture
