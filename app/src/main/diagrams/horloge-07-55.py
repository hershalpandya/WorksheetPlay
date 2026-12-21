"""L'heure 6, question 8: horloge-07-55."""

from clay import Picture
from diagram_shapes import clay_clock

ASKS = "A clock with all 12 numbers and both hands, at 7:55."
YEAR = "P3"
ANSWER = "55 minutes"


def draw() -> Picture:
    picture = Picture(720)
    clay_clock(picture, 360, 360, 320, hour=7, minute=55, numbers=range(1, 13))
    return picture
