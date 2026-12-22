"""L'heure 6, question 5: horloge-11-05."""

from clay import Picture
from diagram_shapes import clay_clock

ASKS = "A clock with all 12 numbers and both hands, at 11:05."
YEAR = "P3"
ANSWER = "11:05"


def draw() -> Picture:
    picture = Picture(720)
    clay_clock(picture, 360, 360, 320, hour=11, minute=5, numbers=range(1, 13))
    return picture
