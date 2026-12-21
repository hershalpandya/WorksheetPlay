"""L'heure 5, question 11: horloges-07-15-06-45-07-45."""

from clay import Picture
from diagram_shapes import clocks, clocks_width

ASKS = "3 clocks side by side, tagged in order: 7:15, 6:45, 7:45."
YEAR = "P2"
ANSWER = "2"


def draw() -> Picture:
    picture = Picture(clocks_width(3))
    clocks(picture, [(7, 15), (6, 45), (7, 45)])
    return picture
