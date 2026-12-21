"""L'heure 7, question 1: horloge-01-45."""

from clay import Picture
from diagram_shapes import clay_clock

ASKS = "A clock with all 12 numbers and both hands, at 1:45."
YEAR = "P3"
ANSWER = "deux heures moins le quart"


def draw() -> Picture:
    picture = Picture(720)
    clay_clock(picture, 360, 360, 320, hour=1, minute=45, numbers=range(1, 13))
    return picture
