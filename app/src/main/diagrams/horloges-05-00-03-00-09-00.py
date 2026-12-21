"""L'heure 8, question 3: horloges-05-00-03-00-09-00."""

from clay import Picture
from diagram_shapes import clocks, clocks_width

ASKS = "3 clocks side by side, tagged in order: 5:00, 3:00, 9:00."
YEAR = "P3"
ANSWER = "2"


def draw() -> Picture:
    picture = Picture(clocks_width(3))
    clocks(picture, [(5, 0), (3, 0), (9, 0)])
    return picture
