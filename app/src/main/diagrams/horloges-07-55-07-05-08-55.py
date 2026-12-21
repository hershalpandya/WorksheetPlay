"""L'heure 6, question 10: horloges-07-55-07-05-08-55."""

from clay import Picture
from diagram_shapes import clocks, clocks_width

ASKS = "3 clocks side by side, tagged in order: 7:55, 7:05, 8:55."
YEAR = "P3"
ANSWER = "1"


def draw() -> Picture:
    picture = Picture(clocks_width(3))
    clocks(picture, [(7, 55), (7, 5), (8, 55)])
    return picture
