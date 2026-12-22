"""L'heure 5, question 11: horloges-06-15-06-45-05-45."""

from clay import Picture
from diagram_shapes import clocks, clocks_width

ASKS = "3 clocks side by side, tagged in order: 6:15, 6:45, 5:45."
YEAR = "P2"
ANSWER = "3"


def draw() -> Picture:
    picture = Picture(clocks_width(3))
    clocks(picture, [(6, 15), (6, 45), (5, 45)])
    return picture
