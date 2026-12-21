"""L'heure 2, question 2: horloges-08-00-04-30-10-15."""

from clay import Picture
from diagram_shapes import clocks, clocks_width

ASKS = "3 clocks side by side, tagged in order: 8:00, 4:30, 10:15."
YEAR = "P1"
ANSWER = "1"


def draw() -> Picture:
    picture = Picture(clocks_width(3))
    clocks(picture, [(8, 0), (4, 30), (10, 15)])
    return picture
