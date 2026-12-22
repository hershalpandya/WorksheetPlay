"""L'heure 7, question 4: horloges-03-10-03-50-04-50."""

from clay import Picture
from diagram_shapes import clocks, clocks_width

ASKS = "3 clocks side by side, tagged in order: 3:10, 3:50, 4:50."
YEAR = "P3"
ANSWER = "2"


def draw() -> Picture:
    picture = Picture(clocks_width(3))
    clocks(picture, [(3, 10), (3, 50), (4, 50)])
    return picture
