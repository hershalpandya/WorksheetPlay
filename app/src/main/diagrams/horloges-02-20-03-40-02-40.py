"""L'heure 6, question 10: horloges-02-20-03-40-02-40."""

from clay import Picture
from diagram_shapes import clocks, clocks_width

ASKS = "3 clocks side by side, tagged in order: 2:20, 3:40, 2:40."
YEAR = "P3"
ANSWER = "3"


def draw() -> Picture:
    picture = Picture(clocks_width(3))
    clocks(picture, [(2, 20), (3, 40), (2, 40)])
    return picture
