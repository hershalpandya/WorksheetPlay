"""Les nombres 1 : plus petit, plus grand, question 3a."""

from clay import Picture
from diagram_shapes import counters

ASKS = "How many orange counters there are, so as to have as many blue ones."
YEAR = "P1"
ANSWER = "7"


def draw() -> Picture:
    picture = Picture(1140)
    counters(picture, "a1", 1, 3, 200, 360, spacing=90, colour="#6fa8dc")
    counters(picture, "b1", 1, 5, 850, 315, spacing=90, colour="#f2a154")
    counters(picture, "b2", 1, 2, 715, 405, spacing=90, colour="#f2a154")
    return picture
