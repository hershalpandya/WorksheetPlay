"""L'heure 7, question 12: horloge-minutes-08-47."""

from clay import Picture
from diagram_shapes import clay_clock

ASKS = "A clock with all 12 numbers and both hands and 60 minute ticks, at 8:47."
YEAR = "P3"
ANSWER = "Il est huit heures quarante-sept."


def draw() -> Picture:
    picture = Picture(720)
    clay_clock(picture, 360, 360, 320, hour=8, minute=47, numbers=range(1, 13), minute_ticks=True)
    return picture
