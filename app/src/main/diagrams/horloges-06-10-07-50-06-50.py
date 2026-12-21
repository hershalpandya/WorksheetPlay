"""L'heure 7, question 4: horloges-06-10-07-50-06-50."""

from clay import Picture
from diagram_shapes import clocks, clocks_width

ASKS = "3 clocks side by side, tagged in order: 6:10, 7:50, 6:50."
YEAR = "P3"
ANSWER = "3"


def draw() -> Picture:
    picture = Picture(clocks_width(3))
    clocks(picture, [(6, 10), (7, 50), (6, 50)])
    return picture
