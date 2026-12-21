"""L'heure 6, question 5: horloge-08-25."""

from clay import Picture
from diagram_shapes import clay_clock

ASKS = "A clock with all 12 numbers and both hands, at 8:25."
YEAR = "P3"
ANSWER = "8:25"


def draw() -> Picture:
    picture = Picture(720)
    clay_clock(picture, 360, 360, 320, hour=8, minute=25, numbers=range(1, 13))
    return picture
