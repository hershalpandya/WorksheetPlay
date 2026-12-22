"""L'heure 5, question 11: horloges-02-15-01-45-01-15."""

from clay import Picture
from diagram_shapes import clocks, clocks_width

ASKS = "3 clocks side by side, tagged in order: 2:15, 1:45, 1:15."
YEAR = "P2"
ANSWER = "2"


def draw() -> Picture:
    picture = Picture(clocks_width(3))
    clocks(picture, [(2, 15), (1, 45), (1, 15)])
    return picture
