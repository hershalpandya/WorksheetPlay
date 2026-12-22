"""L'heure 7, question 2: horloge-06-55."""

from clay import Picture
from diagram_shapes import clay_clock

ASKS = "A clock with all 12 numbers and both hands, at 6:55."
YEAR = "P3"
ANSWER = "5 minutes"


def draw() -> Picture:
    picture = Picture(720)
    clay_clock(picture, 360, 360, 320, hour=6, minute=55, numbers=range(1, 13))
    return picture
