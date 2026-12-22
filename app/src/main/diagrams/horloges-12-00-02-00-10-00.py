"""L'heure 2, question 6: horloges-12-00-02-00-10-00."""

from clay import Picture
from diagram_shapes import clocks, clocks_width

ASKS = "3 clocks side by side, tagged in order: 12:00, 2:00, 10:00."
YEAR = "P1"
ANSWER = "1"


def draw() -> Picture:
    picture = Picture(clocks_width(3))
    clocks(picture, [(12, 0), (2, 0), (10, 0)])
    return picture
