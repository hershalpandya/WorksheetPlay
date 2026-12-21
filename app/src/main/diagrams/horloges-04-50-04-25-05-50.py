"""L'heure 6, question 10: horloges-04-50-04-25-05-50."""

from clay import Picture
from diagram_shapes import clocks, clocks_width

ASKS = "3 clocks side by side, tagged in order: 4:50, 4:25, 5:50."
YEAR = "P3"
ANSWER = "1"


def draw() -> Picture:
    picture = Picture(clocks_width(3))
    clocks(picture, [(4, 50), (4, 25), (5, 50)])
    return picture
