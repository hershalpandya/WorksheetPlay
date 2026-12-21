"""L'heure 5, question 11: horloges-03-30-04-45-02-45."""

from clay import Picture
from diagram_shapes import clocks, clocks_width

ASKS = "3 clocks side by side, tagged in order: 3:30, 4:45, 2:45."
YEAR = "P2"
ANSWER = "3"


def draw() -> Picture:
    picture = Picture(clocks_width(3))
    clocks(picture, [(3, 30), (4, 45), (2, 45)])
    return picture
