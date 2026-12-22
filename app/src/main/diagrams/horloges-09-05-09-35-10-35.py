"""L'heure 6, question 10: horloges-09-05-09-35-10-35."""

from clay import Picture
from diagram_shapes import clocks, clocks_width

ASKS = "3 clocks side by side, tagged in order: 9:05, 9:35, 10:35."
YEAR = "P3"
ANSWER = "2"


def draw() -> Picture:
    picture = Picture(clocks_width(3))
    clocks(picture, [(9, 5), (9, 35), (10, 35)])
    return picture
