"""Les nombres 4 : pair ou impair, question 1a."""

from clay import Picture
from diagram_shapes import counters

ASKS = "Whether every counter has a partner when they stand two by two, and how many counters there are."
YEAR = "P2"
ANSWER = "non, il en reste 1"


def draw() -> Picture:
    picture = Picture(630)
    counters(picture, "paires", 2, 3, 230, 360, spacing=110, colour="#6fa8dc")
    counters(picture, "reste", 1, 1, 480, 305, spacing=110, colour="#f2a154")
    return picture
