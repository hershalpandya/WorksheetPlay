"""L'heure 3, question 2: horloges-12-30-07-00-06-00."""

from clay import Picture
from diagram_shapes import clocks, clocks_width

ASKS = "3 clocks side by side, tagged in order: 12:30, 7:00, 6:00."
YEAR = "P2"
ANSWER = "3"


def draw() -> Picture:
    picture = Picture(clocks_width(3))
    clocks(picture, [(12, 30), (7, 0), (6, 0)])
    return picture
