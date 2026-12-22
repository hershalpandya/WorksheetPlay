"""L'heure 6, question 7: horloge-09-20."""

from clay import Picture
from diagram_shapes import clay_clock

ASKS = "A clock with all 12 numbers and both hands, at 9:20."
YEAR = "P3"
ANSWER = "9"


def draw() -> Picture:
    picture = Picture(720)
    clay_clock(picture, 360, 360, 320, hour=9, minute=20, numbers=range(1, 13))
    return picture
