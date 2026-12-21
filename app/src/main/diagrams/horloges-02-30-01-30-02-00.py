"""L'heure 4, question 5: horloges-02-30-01-30-02-00."""

from clay import Picture
from diagram_shapes import clocks, clocks_width

ASKS = "3 clocks side by side, tagged in order: 2:30, 1:30, 2:00."
YEAR = "P2"
ANSWER = "1"


def draw() -> Picture:
    picture = Picture(clocks_width(3))
    clocks(picture, [(2, 30), (1, 30), (2, 0)])
    return picture
