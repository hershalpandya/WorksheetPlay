"""L'heure 1, question 3: petite-aiguille-05-00."""

from clay import Picture
from diagram_shapes import clay_clock

ASKS = "A clock with all 12 numbers and only the hour hand, at 5:00."
YEAR = "P1"
ANSWER = "cinq heures"


def draw() -> Picture:
    picture = Picture(720)
    clay_clock(picture, 360, 360, 320, hour=5, minute=0, numbers=range(1, 13), hands="hour")
    return picture
