"""L'heure 6, question 6: horloges-09-15-03-45-09-20."""

from clay import Picture
from diagram_shapes import clocks, clocks_width

ASKS = "3 clocks side by side, tagged in order: 9:15, 3:45, 9:20."
YEAR = "P3"
ANSWER = "1"


def draw() -> Picture:
    picture = Picture(clocks_width(3))
    clocks(picture, [(9, 15), (3, 45), (9, 20)])
    return picture
