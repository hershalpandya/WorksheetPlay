"""L'heure 4, question 1: horloge-part-30-10-30."""

from clay import Picture
from diagram_shapes import clay_clock

ASKS = (
    "A clock with all 12 numbers and both hands and the first 30 minutes "
    "coloured, at 10:30."
)
YEAR = "P2"
ANSWER = "30 minutes"


def draw() -> Picture:
    picture = Picture(720)
    clay_clock(picture, 360, 360, 320, hour=10, minute=30, numbers=range(1, 13), shade=30)
    return picture
