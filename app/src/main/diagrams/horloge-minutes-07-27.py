"""L'heure 7, question 11: horloge-minutes-07-27."""

from clay import Picture
from diagram_shapes import clay_clock

ASKS = "A clock with all 12 numbers and both hands and 60 minute ticks, at 7:27."
YEAR = "P3"
ANSWER = "sept heures vingt-sept"


def draw() -> Picture:
    picture = Picture(720)
    clay_clock(picture, 360, 360, 320, hour=7, minute=27, numbers=range(1, 13), minute_ticks=True)
    return picture
