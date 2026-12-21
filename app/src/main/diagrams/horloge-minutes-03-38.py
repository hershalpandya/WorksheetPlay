"""L'heure 7, question 12: horloge-minutes-03-38."""

from clay import Picture
from diagram_shapes import clay_clock

ASKS = "A clock with all 12 numbers and both hands and 60 minute ticks, at 3:38."
YEAR = "P3"
ANSWER = "Il est trois heures trente-huit."


def draw() -> Picture:
    picture = Picture(720)
    clay_clock(picture, 360, 360, 320, hour=3, minute=38, numbers=range(1, 13), minute_ticks=True)
    return picture
