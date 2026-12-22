"""L'heure 2, question 4: horloges-05-00-12-25-04-00."""

from clay import Picture
from diagram_shapes import clocks, clocks_width

ASKS = "3 clocks side by side, tagged in order: 5:00, 12:25, 4:00."
YEAR = "P1"
ANSWER = "1"


def draw() -> Picture:
    picture = Picture(clocks_width(3))
    clocks(picture, [(5, 0), (12, 25), (4, 0)])
    return picture
