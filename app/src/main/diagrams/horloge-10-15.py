"""L'heure 5, question 7: horloge-10-15."""

from clay import Picture
from diagram_shapes import clay_clock

ASKS = "A clock with all 12 numbers and both hands, at 10:15."
YEAR = "P2"
ANSWER = "Ce sont 15 minutes, pas 3."


def draw() -> Picture:
    picture = Picture(720)
    clay_clock(picture, 360, 360, 320, hour=10, minute=15, numbers=range(1, 13))
    return picture
