"""L'heure 8, question 9: horloges-08-30-08-15-09-00."""

from clay import Picture
from diagram_shapes import clocks, clocks_width

ASKS = "3 clocks side by side, tagged in order: 8:30, 8:15, 9:00."
YEAR = "P3"
ANSWER = "2"


def draw() -> Picture:
    picture = Picture(clocks_width(3))
    clocks(picture, [(8, 30), (8, 15), (9, 0)])
    return picture
