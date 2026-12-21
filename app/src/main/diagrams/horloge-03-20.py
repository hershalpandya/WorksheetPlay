"""L'heure 6, question 1: horloge-03-20."""

from clay import Picture
from diagram_shapes import clay_clock

ASKS = "A clock with all 12 numbers and both hands, at 3:20."
YEAR = "P3"
ANSWER = "20 minutes"


def draw() -> Picture:
    picture = Picture(720)
    clay_clock(picture, 360, 360, 320, hour=3, minute=20, numbers=range(1, 13))
    return picture
