"""L'heure 8, question 3: horloges-03-00-09-00-01-00."""

from clay import Picture
from diagram_shapes import clocks, clocks_width

ASKS = "3 clocks side by side, tagged in order: 3:00, 9:00, 1:00."
YEAR = "P3"
ANSWER = "2"


def draw() -> Picture:
    picture = Picture(clocks_width(3))
    clocks(picture, [(3, 0), (9, 0), (1, 0)])
    return picture
