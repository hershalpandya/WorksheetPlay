"""L'heure 6, question 9: horloge-04-35."""

from clay import Picture
from diagram_shapes import clay_clock

ASKS = "A clock with all 12 numbers and both hands, at 4:35."
YEAR = "P3"
ANSWER = "quatre heures trente-cinq"


def draw() -> Picture:
    picture = Picture(720)
    clay_clock(picture, 360, 360, 320, hour=4, minute=35, numbers=range(1, 13))
    return picture
