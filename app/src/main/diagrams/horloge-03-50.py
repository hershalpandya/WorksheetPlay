"""L'heure 6, question 9: horloge-03-50."""

from clay import Picture
from diagram_shapes import clay_clock

ASKS = "A clock with all 12 numbers and both hands, at 3:50."
YEAR = "P3"
ANSWER = "trois heures cinquante"


def draw() -> Picture:
    picture = Picture(720)
    clay_clock(picture, 360, 360, 320, hour=3, minute=50, numbers=range(1, 13))
    return picture
