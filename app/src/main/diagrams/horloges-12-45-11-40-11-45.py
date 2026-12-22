"""L'heure 6, question 10: horloges-12-45-11-40-11-45."""

from clay import Picture
from diagram_shapes import clocks, clocks_width

ASKS = "3 clocks side by side, tagged in order: 12:45, 11:40, 11:45."
YEAR = "P3"
ANSWER = "3"


def draw() -> Picture:
    picture = Picture(clocks_width(3))
    clocks(picture, [(12, 45), (11, 40), (11, 45)])
    return picture
