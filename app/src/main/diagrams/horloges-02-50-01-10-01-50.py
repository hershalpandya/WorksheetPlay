"""L'heure 7, question 4: horloges-02-50-01-10-01-50."""

from clay import Picture
from diagram_shapes import clocks, clocks_width

ASKS = "3 clocks side by side, tagged in order: 2:50, 1:10, 1:50."
YEAR = "P3"
ANSWER = "3"


def draw() -> Picture:
    picture = Picture(clocks_width(3))
    clocks(picture, [(2, 50), (1, 10), (1, 50)])
    return picture
