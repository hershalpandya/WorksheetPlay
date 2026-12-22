"""L'heure 8, question 3: horloges-06-00-04-00-08-00."""

from clay import Picture
from diagram_shapes import clocks, clocks_width

ASKS = "3 clocks side by side, tagged in order: 6:00, 4:00, 8:00."
YEAR = "P3"
ANSWER = "2"


def draw() -> Picture:
    picture = Picture(clocks_width(3))
    clocks(picture, [(6, 0), (4, 0), (8, 0)])
    return picture
