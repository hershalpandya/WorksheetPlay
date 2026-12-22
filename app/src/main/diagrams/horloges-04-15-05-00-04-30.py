"""L'heure 8, question 9: horloges-04-15-05-00-04-30."""

from clay import Picture
from diagram_shapes import clocks, clocks_width

ASKS = "3 clocks side by side, tagged in order: 4:15, 5:00, 4:30."
YEAR = "P3"
ANSWER = "3"


def draw() -> Picture:
    picture = Picture(clocks_width(3))
    clocks(picture, [(4, 15), (5, 0), (4, 30)])
    return picture
