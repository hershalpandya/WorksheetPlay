"""L'heure, question 1: a clock with only an hour hand, at four o'clock."""

from clay import Picture
from diagram_shapes import clock

ASKS = "A clock with all 12 numbers and one hour hand pointing at 4: what hour is it?"
YEAR = "P1"
ANSWER = "4"


def draw() -> Picture:
    picture = Picture(720)
    clock(picture, 360, 360, 320, hour=4, minute=0, numbers=range(1, 13), hands="hour", look="clay")
    return picture
