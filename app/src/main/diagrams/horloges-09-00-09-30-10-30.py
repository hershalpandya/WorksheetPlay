"""L'heure 4, question 5: horloges-09-00-09-30-10-30."""

from clay import Picture
from diagram_shapes import clocks, clocks_width

ASKS = "3 clocks side by side, tagged in order: 9:00, 9:30, 10:30."
YEAR = "P2"
ANSWER = "2"


def draw() -> Picture:
    picture = Picture(clocks_width(3))
    clocks(picture, [(9, 0), (9, 30), (10, 30)])
    return picture
