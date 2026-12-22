"""L'heure 2, question 6: horloge-12-00."""

from clay import Picture
from diagram_shapes import clay_clock

ASKS = "A clock with all 12 numbers and both hands, at 12:00."
YEAR = "P1"
ANSWER = "midi"


def draw() -> Picture:
    picture = Picture(720)
    clay_clock(picture, 360, 360, 320, hour=12, minute=0, numbers=range(1, 13))
    return picture
