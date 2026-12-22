"""L'heure 6, question 9: horloge-08-40."""

from clay import Picture
from diagram_shapes import clay_clock

ASKS = "A clock with all 12 numbers and both hands, at 8:40."
YEAR = "P3"
ANSWER = "huit heures quarante"


def draw() -> Picture:
    picture = Picture(720)
    clay_clock(picture, 360, 360, 320, hour=8, minute=40, numbers=range(1, 13))
    return picture
