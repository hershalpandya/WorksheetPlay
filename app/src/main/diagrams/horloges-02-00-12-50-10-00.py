"""L'heure 3, question 8: horloges-02-00-12-50-10-00."""

from clay import Picture
from diagram_shapes import clocks, clocks_width

ASKS = "3 clocks side by side, tagged in order: 2:00, 12:50, 10:00."
YEAR = "P2"
ANSWER = "3"


def draw() -> Picture:
    picture = Picture(clocks_width(3))
    clocks(picture, [(2, 0), (12, 50), (10, 0)])
    return picture
