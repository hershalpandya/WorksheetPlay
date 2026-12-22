"""L'heure 8, question 9: horloges-09-15-09-30-10-00."""

from clay import Picture
from diagram_shapes import clocks, clocks_width

ASKS = "3 clocks side by side, tagged in order: 9:15, 9:30, 10:00."
YEAR = "P3"
ANSWER = "2"


def draw() -> Picture:
    picture = Picture(clocks_width(3))
    clocks(picture, [(9, 15), (9, 30), (10, 0)])
    return picture
