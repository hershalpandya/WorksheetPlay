"""L'heure 6, question 8: horloge-02-35."""

from clay import Picture
from diagram_shapes import clay_clock

ASKS = "A clock with all 12 numbers and both hands, at 2:35."
YEAR = "P3"
ANSWER = "35 minutes"


def draw() -> Picture:
    picture = Picture(720)
    clay_clock(picture, 360, 360, 320, hour=2, minute=35, numbers=range(1, 13))
    return picture
