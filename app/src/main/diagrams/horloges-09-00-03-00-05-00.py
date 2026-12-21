"""L'heure 1, question 6: horloges-09-00-03-00-05-00."""

from clay import Picture
from diagram_shapes import clocks, clocks_width

ASKS = "3 clocks side by side, tagged in order: 9:00, 3:00, 5:00."
YEAR = "P1"
ANSWER = "1"


def draw() -> Picture:
    picture = Picture(clocks_width(3))
    clocks(picture, [(9, 0), (3, 0), (5, 0)])
    return picture
