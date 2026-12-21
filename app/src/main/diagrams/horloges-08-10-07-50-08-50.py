"""L'heure 7, question 4: horloges-08-10-07-50-08-50."""

from clay import Picture
from diagram_shapes import clocks, clocks_width

ASKS = "3 clocks side by side, tagged in order: 8:10, 7:50, 8:50."
YEAR = "P3"
ANSWER = "2"


def draw() -> Picture:
    picture = Picture(clocks_width(3))
    clocks(picture, [(8, 10), (7, 50), (8, 50)])
    return picture
