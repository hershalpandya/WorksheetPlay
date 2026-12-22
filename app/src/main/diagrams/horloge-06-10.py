"""L'heure 6, question 1: horloge-06-10."""

from clay import Picture
from diagram_shapes import clay_clock

ASKS = "A clock with all 12 numbers and both hands, at 6:10."
YEAR = "P3"
ANSWER = "10 minutes"


def draw() -> Picture:
    picture = Picture(720)
    clay_clock(picture, 360, 360, 320, hour=6, minute=10, numbers=range(1, 13))
    return picture
