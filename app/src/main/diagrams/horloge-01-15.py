"""L'heure 5, question 4: horloge-01-15."""

from clay import Picture
from diagram_shapes import clay_clock

ASKS = "A clock with all 12 numbers and both hands, at 1:15."
YEAR = "P2"
ANSWER = "1:15"


def draw() -> Picture:
    picture = Picture(720)
    clay_clock(picture, 360, 360, 320, hour=1, minute=15, numbers=range(1, 13))
    return picture
