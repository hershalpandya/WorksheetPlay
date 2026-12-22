"""L'heure 6, question 6: horloges-06-25-01-30-06-05."""

from clay import Picture
from diagram_shapes import clocks, clocks_width

ASKS = "3 clocks side by side, tagged in order: 6:25, 1:30, 6:05."
YEAR = "P3"
ANSWER = "3"


def draw() -> Picture:
    picture = Picture(clocks_width(3))
    clocks(picture, [(6, 25), (1, 30), (6, 5)])
    return picture
