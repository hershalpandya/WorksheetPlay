"""L'heure 5, question 3: horloges-06-30-06-15-07-15."""

from clay import Picture
from diagram_shapes import clocks, clocks_width

ASKS = "3 clocks side by side, tagged in order: 6:30, 6:15, 7:15."
YEAR = "P2"
ANSWER = "2"


def draw() -> Picture:
    picture = Picture(clocks_width(3))
    clocks(picture, [(6, 30), (6, 15), (7, 15)])
    return picture
