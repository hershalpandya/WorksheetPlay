"""L'heure 7, question 10: horloge-minutes-04-16."""

from clay import Picture
from diagram_shapes import clay_clock

ASKS = "A clock with all 12 numbers and both hands and 60 minute ticks, at 4:16."
YEAR = "P3"
ANSWER = "quatre heures seize"


def draw() -> Picture:
    picture = Picture(720)
    clay_clock(picture, 360, 360, 320, hour=4, minute=16, numbers=range(1, 13), minute_ticks=True)
    return picture
