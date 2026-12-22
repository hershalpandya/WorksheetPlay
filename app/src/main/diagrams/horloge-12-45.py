"""L'heure 5, question 12: horloge-12-45."""

from clay import Picture
from diagram_shapes import clay_clock

ASKS = "A clock with all 12 numbers and both hands, at 12:45."
YEAR = "P2"
ANSWER = "une heure moins le quart"


def draw() -> Picture:
    picture = Picture(720)
    clay_clock(picture, 360, 360, 320, hour=12, minute=45, numbers=range(1, 13))
    return picture
