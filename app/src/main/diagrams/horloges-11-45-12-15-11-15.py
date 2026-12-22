"""L'heure 5, question 11: horloges-11-45-12-15-11-15."""

from clay import Picture
from diagram_shapes import clocks, clocks_width

ASKS = "3 clocks side by side, tagged in order: 11:45, 12:15, 11:15."
YEAR = "P2"
ANSWER = "1"


def draw() -> Picture:
    picture = Picture(clocks_width(3))
    clocks(picture, [(11, 45), (12, 15), (11, 15)])
    return picture
