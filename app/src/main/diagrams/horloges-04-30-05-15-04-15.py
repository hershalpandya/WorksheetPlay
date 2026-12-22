"""L'heure 5, question 3: horloges-04-30-05-15-04-15."""

from clay import Picture
from diagram_shapes import clocks, clocks_width

ASKS = "3 clocks side by side, tagged in order: 4:30, 5:15, 4:15."
YEAR = "P2"
ANSWER = "3"


def draw() -> Picture:
    picture = Picture(clocks_width(3))
    clocks(picture, [(4, 30), (5, 15), (4, 15)])
    return picture
