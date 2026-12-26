"""Les nombres 4 : pair ou impair, question 2b."""

from clay import Picture
from diagram_shapes import counters

ASKS = "Whether every counter has a partner when they stand two by two, and how many counters there are."
YEAR = "P2"
ANSWER = "12, pair"


def draw() -> Picture:
    picture = Picture(930)
    counters(picture, "paires", 2, 6, 395, 360, spacing=110, colour="#6fa8dc")
    return picture
