"""L'heure 5, question 3: horloges-05-15-06-15-05-30."""

from clay import Picture
from diagram_shapes import clocks, clocks_width

ASKS = "3 clocks side by side, tagged in order: 5:15, 6:15, 5:30."
YEAR = "P2"
ANSWER = "1"


def draw() -> Picture:
    picture = Picture(clocks_width(3))
    clocks(picture, [(5, 15), (6, 15), (5, 30)])
    return picture
