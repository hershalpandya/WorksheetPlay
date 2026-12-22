"""L'heure 2, question 9: horloges-04-00-08-00-02-00."""

from clay import Picture
from diagram_shapes import clocks, clocks_width

ASKS = "3 clocks side by side, tagged in order: 4:00, 8:00, 2:00."
YEAR = "P1"
ANSWER = "2"


def draw() -> Picture:
    picture = Picture(clocks_width(3))
    clocks(picture, [(4, 0), (8, 0), (2, 0)])
    return picture
