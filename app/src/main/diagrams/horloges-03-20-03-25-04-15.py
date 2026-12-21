"""L'heure 6, question 6: horloges-03-20-03-25-04-15."""

from clay import Picture
from diagram_shapes import clocks, clocks_width

ASKS = "3 clocks side by side, tagged in order: 3:20, 3:25, 4:15."
YEAR = "P3"
ANSWER = "1"


def draw() -> Picture:
    picture = Picture(clocks_width(3))
    clocks(picture, [(3, 20), (3, 25), (4, 15)])
    return picture
