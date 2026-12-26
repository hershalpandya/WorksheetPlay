"""Les nombres 4 : pair ou impair, question 1b."""

from clay import Picture
from diagram_shapes import counters

ASKS = "Whether every counter has a partner when they stand two by two, and how many counters there are."
YEAR = "P2"
ANSWER = "oui, il n’en reste pas"


def draw() -> Picture:
    picture = Picture(710)
    counters(picture, "paires", 2, 4, 285, 360, spacing=110, colour="#6fa8dc")
    return picture
