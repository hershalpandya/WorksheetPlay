"""L'heure 6, question 1: horloge-12-15."""

from clay import Picture
from diagram_shapes import clay_clock

ASKS = "A clock with all 12 numbers and both hands, at 12:15."
YEAR = "P3"
ANSWER = "15 minutes"


def draw() -> Picture:
    picture = Picture(720)
    clay_clock(picture, 360, 360, 320, hour=12, minute=15, numbers=range(1, 13))
    return picture
