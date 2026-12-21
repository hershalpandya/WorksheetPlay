"""L'heure 1, question 9: horloges-10-00-11-00-07-00."""

from clay import Picture
from diagram_shapes import clocks, clocks_width

ASKS = "3 clocks side by side, tagged in order: 10:00, 11:00, 7:00."
YEAR = "P1"
ANSWER = "3"


def draw() -> Picture:
    picture = Picture(clocks_width(3))
    clocks(picture, [(10, 0), (11, 0), (7, 0)])
    return picture
