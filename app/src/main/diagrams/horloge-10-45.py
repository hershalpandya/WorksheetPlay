"""L'heure 5, question 9: horloge-10-45."""

from clay import Picture
from diagram_shapes import clay_clock

ASKS = "A clock with all 12 numbers and both hands, at 10:45."
YEAR = "P2"
ANSWER = "onze heures moins le quart"


def draw() -> Picture:
    picture = Picture(720)
    clay_clock(picture, 360, 360, 320, hour=10, minute=45, numbers=range(1, 13))
    return picture
