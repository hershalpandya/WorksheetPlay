"""Les nombres 4 : pair ou impair, question 2e."""

from clay import Picture
from diagram_shapes import counters

ASKS = "Whether every counter has a partner when they stand two by two, and how many counters there are."
YEAR = "P2"
ANSWER = "13, impair"


def draw() -> Picture:
    picture = Picture(960)
    counters(picture, "paires", 2, 6, 395, 360, spacing=110, colour="#6fa8dc")
    counters(picture, "reste", 1, 1, 810, 305, spacing=110, colour="#f2a154")
    return picture
