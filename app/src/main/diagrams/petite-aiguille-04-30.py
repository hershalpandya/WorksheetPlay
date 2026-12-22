"""L'heure 4, question 3: petite-aiguille-04-30."""

from clay import Picture
from diagram_shapes import clay_clock

ASKS = "A clock with all 12 numbers and only the hour hand, at 4:30."
YEAR = "P2"
ANSWER = "4"


def draw() -> Picture:
    picture = Picture(720)
    clay_clock(picture, 360, 360, 320, hour=4, minute=30, numbers=range(1, 13), hands="hour")
    return picture
