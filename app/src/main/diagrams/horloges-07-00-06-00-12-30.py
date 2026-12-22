"""L'heure 3, question 8: horloges-07-00-06-00-12-30."""

from clay import Picture
from diagram_shapes import clocks, clocks_width

ASKS = "3 clocks side by side, tagged in order: 7:00, 6:00, 12:30."
YEAR = "P2"
ANSWER = "2"


def draw() -> Picture:
    picture = Picture(clocks_width(3))
    clocks(picture, [(7, 0), (6, 0), (12, 30)])
    return picture
