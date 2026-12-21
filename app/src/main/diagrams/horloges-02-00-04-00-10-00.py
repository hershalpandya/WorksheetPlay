"""L'heure 8, question 3: horloges-02-00-04-00-10-00."""

from clay import Picture
from diagram_shapes import clocks, clocks_width

ASKS = "3 clocks side by side, tagged in order: 2:00, 4:00, 10:00."
YEAR = "P3"
ANSWER = "1"


def draw() -> Picture:
    picture = Picture(clocks_width(3))
    clocks(picture, [(2, 0), (4, 0), (10, 0)])
    return picture
