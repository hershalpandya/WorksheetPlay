"""L'heure 7, question 2: horloge-03-35."""

from clay import Picture
from diagram_shapes import clay_clock

ASKS = "A clock with all 12 numbers and both hands, at 3:35."
YEAR = "P3"
ANSWER = "25 minutes"


def draw() -> Picture:
    picture = Picture(720)
    clay_clock(picture, 360, 360, 320, hour=3, minute=35, numbers=range(1, 13))
    return picture
