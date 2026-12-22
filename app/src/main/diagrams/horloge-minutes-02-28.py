"""L'heure 7, question 10: horloge-minutes-02-28."""

from clay import Picture
from diagram_shapes import clay_clock

ASKS = "A clock with all 12 numbers and both hands and 60 minute ticks, at 2:28."
YEAR = "P3"
ANSWER = "deux heures vingt-huit"


def draw() -> Picture:
    picture = Picture(720)
    clay_clock(picture, 360, 360, 320, hour=2, minute=28, numbers=range(1, 13), minute_ticks=True)
    return picture
