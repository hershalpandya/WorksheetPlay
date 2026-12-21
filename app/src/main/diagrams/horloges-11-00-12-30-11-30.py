"""L'heure 4, question 5: horloges-11-00-12-30-11-30."""

from clay import Picture
from diagram_shapes import clocks, clocks_width

ASKS = "3 clocks side by side, tagged in order: 11:00, 12:30, 11:30."
YEAR = "P2"
ANSWER = "3"


def draw() -> Picture:
    picture = Picture(clocks_width(3))
    clocks(picture, [(11, 0), (12, 30), (11, 30)])
    return picture
