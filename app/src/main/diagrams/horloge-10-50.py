"""L'heure 7, question 2: horloge-10-50."""

from clay import Picture
from diagram_shapes import clay_clock

ASKS = "A clock with all 12 numbers and both hands, at 10:50."
YEAR = "P3"
ANSWER = "10 minutes"


def draw() -> Picture:
    picture = Picture(720)
    clay_clock(picture, 360, 360, 320, hour=10, minute=50, numbers=range(1, 13))
    return picture
