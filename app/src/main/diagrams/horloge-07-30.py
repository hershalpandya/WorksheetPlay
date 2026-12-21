"""L'heure 4, question 4: horloge-07-30."""

from clay import Picture
from diagram_shapes import clay_clock

ASKS = "A clock with all 12 numbers and both hands, at 7:30."
YEAR = "P2"
ANSWER = "sept heures et demie"


def draw() -> Picture:
    picture = Picture(720)
    clay_clock(picture, 360, 360, 320, hour=7, minute=30, numbers=range(1, 13))
    return picture
