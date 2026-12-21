"""L'heure, question 9: a clock with 60 minute ticks and the minute hand stressed, at 7:35."""

from clay import Picture
from diagram_shapes import clock

ASKS = "A clock with all 12 numbers and 60 ticks, 7:35, the minute hand stressed: read the minutes."
YEAR = "P3"
ANSWER = "35"


def draw() -> Picture:
    picture = Picture(720)
    clock(
        picture,
        360,
        360,
        320,
        hour=7,
        minute=35,
        numbers=range(1, 13),
        minute_ticks=True,
        emphasis="minute",
        look="clay",
    )
    return picture
