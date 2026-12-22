"""L'heure 7, question 5: horloge-06-35."""

from clay import Picture
from diagram_shapes import clay_clock

ASKS = "A clock with all 12 numbers and both hands, at 6:35."
YEAR = "P3"
ANSWER = "sept heures moins vingt-cinq"


def draw() -> Picture:
    picture = Picture(720)
    clay_clock(picture, 360, 360, 320, hour=6, minute=35, numbers=range(1, 13))
    return picture
