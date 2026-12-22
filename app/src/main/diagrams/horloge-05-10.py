"""L'heure 6, question 7: horloge-05-10."""

from clay import Picture
from diagram_shapes import clay_clock

ASKS = "A clock with all 12 numbers and both hands, at 5:10."
YEAR = "P3"
ANSWER = "5"


def draw() -> Picture:
    picture = Picture(720)
    clay_clock(picture, 360, 360, 320, hour=5, minute=10, numbers=range(1, 13))
    return picture
