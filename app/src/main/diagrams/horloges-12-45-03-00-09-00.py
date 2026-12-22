"""L'heure 3, question 2: horloges-12-45-03-00-09-00."""

from clay import Picture
from diagram_shapes import clocks, clocks_width

ASKS = "3 clocks side by side, tagged in order: 12:45, 3:00, 9:00."
YEAR = "P2"
ANSWER = "3"


def draw() -> Picture:
    picture = Picture(clocks_width(3))
    clocks(picture, [(12, 45), (3, 0), (9, 0)])
    return picture
