"""L'heure 7, question 12: horloge-minutes-01-56."""

from clay import Picture
from diagram_shapes import clay_clock

ASKS = "A clock with all 12 numbers and both hands and 60 minute ticks, at 1:56."
YEAR = "P3"
ANSWER = "Il est une heure cinquante-six."


def draw() -> Picture:
    picture = Picture(720)
    clay_clock(picture, 360, 360, 320, hour=1, minute=56, numbers=range(1, 13), minute_ticks=True)
    return picture
