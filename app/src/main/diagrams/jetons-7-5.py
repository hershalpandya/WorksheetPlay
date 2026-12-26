"""Les nombres 1 : plus petit, plus grand, question 1a."""

from clay import Picture
from diagram_shapes import counters

ASKS = "Which colour has more counters."
YEAR = "P1"
ANSWER = "plus de bleus"


def draw() -> Picture:
    picture = Picture(1140)
    counters(picture, "a1", 1, 5, 290, 315, spacing=90, colour="#6fa8dc")
    counters(picture, "a2", 1, 2, 155, 405, spacing=90, colour="#6fa8dc")
    counters(picture, "b1", 1, 5, 850, 360, spacing=90, colour="#f2a154")
    return picture
