"""L'heure 2, question 2: horloges-05-30-09-15-02-00."""

from clay import Picture
from diagram_shapes import clocks, clocks_width

ASKS = "3 clocks side by side, tagged in order: 5:30, 9:15, 2:00."
YEAR = "P1"
ANSWER = "3"


def draw() -> Picture:
    picture = Picture(clocks_width(3))
    clocks(picture, [(5, 30), (9, 15), (2, 0)])
    return picture
