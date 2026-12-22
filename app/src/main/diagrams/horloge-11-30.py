"""L'heure 4, question 6: horloge-11-30."""

from clay import Picture
from diagram_shapes import clay_clock

ASKS = "A clock with all 12 numbers and both hands, at 11:30."
YEAR = "P2"
ANSWER = "11:30"


def draw() -> Picture:
    picture = Picture(720)
    clay_clock(picture, 360, 360, 320, hour=11, minute=30, numbers=range(1, 13))
    return picture
