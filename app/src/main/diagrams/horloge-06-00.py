"""L'heure 1, question 10: horloge-06-00."""

from clay import Picture
from diagram_shapes import clay_clock

ASKS = "A clock with all 12 numbers and both hands, at 6:00."
YEAR = "P1"
ANSWER = "La petite aiguille est sur le 6."


def draw() -> Picture:
    picture = Picture(720)
    clay_clock(picture, 360, 360, 320, hour=6, minute=0, numbers=range(1, 13))
    return picture
