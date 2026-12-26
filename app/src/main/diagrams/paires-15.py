"""Les nombres 4 : pair ou impair, question 2c."""

from clay import Picture
from diagram_shapes import counters

ASKS = "Whether every counter has a partner when they stand two by two, and how many counters there are."
YEAR = "P2"
ANSWER = "15, impair"


def draw() -> Picture:
    picture = Picture(1070)
    counters(picture, "paires", 2, 7, 450, 360, spacing=110, colour="#6fa8dc")
    counters(picture, "reste", 1, 1, 920, 305, spacing=110, colour="#f2a154")
    return picture
