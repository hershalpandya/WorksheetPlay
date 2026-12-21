"""L'heure 6, question 6: horloges-05-05-05-25-05-20."""

from clay import Picture
from diagram_shapes import clocks, clocks_width

ASKS = "3 clocks side by side, tagged in order: 5:05, 5:25, 5:20."
YEAR = "P3"
ANSWER = "2"


def draw() -> Picture:
    picture = Picture(clocks_width(3))
    clocks(picture, [(5, 5), (5, 25), (5, 20)])
    return picture
