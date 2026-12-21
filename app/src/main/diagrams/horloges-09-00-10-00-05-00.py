"""L'heure 1, question 9: horloges-09-00-10-00-05-00."""

from clay import Picture
from diagram_shapes import clocks, clocks_width

ASKS = "3 clocks side by side, tagged in order: 9:00, 10:00, 5:00."
YEAR = "P1"
ANSWER = "3"


def draw() -> Picture:
    picture = Picture(clocks_width(3))
    clocks(picture, [(9, 0), (10, 0), (5, 0)])
    return picture
