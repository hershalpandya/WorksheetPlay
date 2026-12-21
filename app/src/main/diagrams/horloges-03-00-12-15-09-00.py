"""L'heure 3, question 8: horloges-03-00-12-15-09-00."""

from clay import Picture
from diagram_shapes import clocks, clocks_width

ASKS = "3 clocks side by side, tagged in order: 3:00, 12:15, 9:00."
YEAR = "P2"
ANSWER = "1"


def draw() -> Picture:
    picture = Picture(clocks_width(3))
    clocks(picture, [(3, 0), (12, 15), (9, 0)])
    return picture
