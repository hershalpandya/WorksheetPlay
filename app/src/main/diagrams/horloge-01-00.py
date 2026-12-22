"""L'heure 1, question 12: horloge-01-00."""

from clay import Picture
from diagram_shapes import clay_clock

ASKS = "A clock with all 12 numbers and both hands, at 1:00."
YEAR = "P1"
ANSWER = "une heure"


def draw() -> Picture:
    picture = Picture(720)
    clay_clock(picture, 360, 360, 320, hour=1, minute=0, numbers=range(1, 13))
    return picture
