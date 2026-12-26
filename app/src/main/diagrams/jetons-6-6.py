"""Les nombres 1 : plus petit, plus grand, question 7c."""

from clay import Picture
from diagram_shapes import counters

ASKS = "The two quantities 2 and 6, to choose the sign between them."
YEAR = "P1"
ANSWER = "="


def draw() -> Picture:
    picture = Picture(1140)
    counters(picture, "a1", 1, 5, 290, 315, spacing=90, colour="#6fa8dc")
    counters(picture, "a2", 1, 1, 110, 405, spacing=90, colour="#6fa8dc")
    counters(picture, "b1", 1, 5, 850, 315, spacing=90, colour="#f2a154")
    counters(picture, "b2", 1, 1, 670, 405, spacing=90, colour="#f2a154")
    return picture
