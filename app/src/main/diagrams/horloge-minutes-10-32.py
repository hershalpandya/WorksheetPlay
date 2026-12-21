"""L'heure 7, question 11: horloge-minutes-10-32."""

from clay import Picture
from diagram_shapes import clay_clock

ASKS = "A clock with all 12 numbers and both hands and 60 minute ticks, at 10:32."
YEAR = "P3"
ANSWER = "dix heures trente-deux"


def draw() -> Picture:
    picture = Picture(720)
    clay_clock(picture, 360, 360, 320, hour=10, minute=32, numbers=range(1, 13), minute_ticks=True)
    return picture
