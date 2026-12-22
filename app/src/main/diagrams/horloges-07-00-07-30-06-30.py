"""L'heure 4, question 5: horloges-07-00-07-30-06-30."""

from clay import Picture
from diagram_shapes import clocks, clocks_width

ASKS = "3 clocks side by side, tagged in order: 7:00, 7:30, 6:30."
YEAR = "P2"
ANSWER = "2"


def draw() -> Picture:
    picture = Picture(clocks_width(3))
    clocks(picture, [(7, 0), (7, 30), (6, 30)])
    return picture
