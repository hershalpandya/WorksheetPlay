"""L'heure 8, question 3: horloges-07-00-09-00-05-00."""

from clay import Picture
from diagram_shapes import clocks, clocks_width

ASKS = "3 clocks side by side, tagged in order: 7:00, 9:00, 5:00."
YEAR = "P3"
ANSWER = "1"


def draw() -> Picture:
    picture = Picture(clocks_width(3))
    clocks(picture, [(7, 0), (9, 0), (5, 0)])
    return picture
