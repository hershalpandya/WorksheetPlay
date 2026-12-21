"""L'heure 2, question 2: horloges-11-30-09-00-04-15."""

from clay import Picture
from diagram_shapes import clocks, clocks_width

ASKS = "3 clocks side by side, tagged in order: 11:30, 9:00, 4:15."
YEAR = "P1"
ANSWER = "2"


def draw() -> Picture:
    picture = Picture(clocks_width(3))
    clocks(picture, [(11, 30), (9, 0), (4, 15)])
    return picture
