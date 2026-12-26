"""Les nombres 4 : pair ou impair, question 2d."""

from clay import Picture
from diagram_shapes import counters

ASKS = "Whether every counter has a partner when they stand two by two, and how many counters there are."
YEAR = "P2"
ANSWER = "16, pair"


def draw() -> Picture:
    picture = Picture(1150)
    counters(picture, "paires", 2, 8, 505, 360, spacing=110, colour="#6fa8dc")
    return picture
