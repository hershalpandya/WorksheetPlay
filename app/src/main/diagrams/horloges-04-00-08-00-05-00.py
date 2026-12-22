"""L'heure 1, question 9: horloges-04-00-08-00-05-00."""

from clay import Picture
from diagram_shapes import clocks, clocks_width

ASKS = "3 clocks side by side, tagged in order: 4:00, 8:00, 5:00."
YEAR = "P1"
ANSWER = "1"


def draw() -> Picture:
    picture = Picture(clocks_width(3))
    clocks(picture, [(4, 0), (8, 0), (5, 0)])
    return picture
