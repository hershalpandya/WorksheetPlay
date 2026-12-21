"""L'heure 6, question 6: horloges-10-40-08-50-08-10."""

from clay import Picture
from diagram_shapes import clocks, clocks_width

ASKS = "3 clocks side by side, tagged in order: 10:40, 8:50, 8:10."
YEAR = "P3"
ANSWER = "3"


def draw() -> Picture:
    picture = Picture(clocks_width(3))
    clocks(picture, [(10, 40), (8, 50), (8, 10)])
    return picture
