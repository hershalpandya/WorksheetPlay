"""L'heure 4, question 3: petite-aiguille-09-30."""

from clay import Picture
from diagram_shapes import clay_clock

ASKS = "A clock with all 12 numbers and only the hour hand, at 9:30."
YEAR = "P2"
ANSWER = "9"


def draw() -> Picture:
    picture = Picture(720)
    clay_clock(picture, 360, 360, 320, hour=9, minute=30, numbers=range(1, 13), hands="hour")
    return picture
