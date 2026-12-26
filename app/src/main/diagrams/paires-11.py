"""Les nombres 4 : pair ou impair, question 2a."""

from clay import Picture
from diagram_shapes import counters

ASKS = "Whether every counter has a partner when they stand two by two, and how many counters there are."
YEAR = "P2"
ANSWER = "11, impair"


def draw() -> Picture:
    picture = Picture(850)
    counters(picture, "paires", 2, 5, 340, 360, spacing=110, colour="#6fa8dc")
    counters(picture, "reste", 1, 1, 700, 305, spacing=110, colour="#f2a154")
    return picture
