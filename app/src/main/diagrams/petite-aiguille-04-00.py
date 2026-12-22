"""L'heure 1, question 2: petite-aiguille-04-00."""

from clay import Picture
from diagram_shapes import clay_clock

ASKS = "A clock with all 12 numbers and only the hour hand, at 4:00."
YEAR = "P1"
ANSWER = "le 4"


def draw() -> Picture:
    picture = Picture(720)
    clay_clock(picture, 360, 360, 320, hour=4, minute=0, numbers=range(1, 13), hands="hour")
    return picture
