"""L'heure 3, question 8: horloges-12-25-05-00-07-00."""

from clay import Picture
from diagram_shapes import clocks, clocks_width

ASKS = "3 clocks side by side, tagged in order: 12:25, 5:00, 7:00."
YEAR = "P2"
ANSWER = "2"


def draw() -> Picture:
    picture = Picture(clocks_width(3))
    clocks(picture, [(12, 25), (5, 0), (7, 0)])
    return picture
