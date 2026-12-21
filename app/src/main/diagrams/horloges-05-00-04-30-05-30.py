"""L'heure 4, question 5: horloges-05-00-04-30-05-30."""

from clay import Picture
from diagram_shapes import clocks, clocks_width

ASKS = "3 clocks side by side, tagged in order: 5:00, 4:30, 5:30."
YEAR = "P2"
ANSWER = "3"


def draw() -> Picture:
    picture = Picture(clocks_width(3))
    clocks(picture, [(5, 0), (4, 30), (5, 30)])
    return picture
