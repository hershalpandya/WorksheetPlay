"""L'heure 8, question 9: horloges-05-15-05-30-06-00."""

from clay import Picture
from diagram_shapes import clocks, clocks_width

ASKS = "3 clocks side by side, tagged in order: 5:15, 5:30, 6:00."
YEAR = "P3"
ANSWER = "1"


def draw() -> Picture:
    picture = Picture(clocks_width(3))
    clocks(picture, [(5, 15), (5, 30), (6, 0)])
    return picture
