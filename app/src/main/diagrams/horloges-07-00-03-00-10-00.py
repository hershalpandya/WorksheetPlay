"""L'heure 2, question 9: horloges-07-00-03-00-10-00."""

from clay import Picture
from diagram_shapes import clocks, clocks_width

ASKS = "3 clocks side by side, tagged in order: 7:00, 3:00, 10:00."
YEAR = "P1"
ANSWER = "1"


def draw() -> Picture:
    picture = Picture(clocks_width(3))
    clocks(picture, [(7, 0), (3, 0), (10, 0)])
    return picture
