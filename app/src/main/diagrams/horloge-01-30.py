"""L'heure 4, question 4: horloge-01-30."""

from clay import Picture
from diagram_shapes import clay_clock

ASKS = "A clock with all 12 numbers and both hands, at 1:30."
YEAR = "P2"
ANSWER = "une heure et demie"


def draw() -> Picture:
    picture = Picture(720)
    clay_clock(picture, 360, 360, 320, hour=1, minute=30, numbers=range(1, 13))
    return picture
