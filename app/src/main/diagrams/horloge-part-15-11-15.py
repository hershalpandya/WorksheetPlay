"""L'heure 5, question 2: horloge-part-15-11-15."""

from clay import Picture
from diagram_shapes import clay_clock

ASKS = (
    "A clock with all 12 numbers and both hands and the first 15 minutes "
    "coloured, at 11:15."
)
YEAR = "P2"
ANSWER = "15 minutes"


def draw() -> Picture:
    picture = Picture(720)
    clay_clock(picture, 360, 360, 320, hour=11, minute=15, numbers=range(1, 13), shade=15)
    return picture
