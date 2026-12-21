"""L'heure 3, question 8: horloges-09-00-03-00-12-45."""

from clay import Picture
from diagram_shapes import clocks, clocks_width

ASKS = "3 clocks side by side, tagged in order: 9:00, 3:00, 12:45."
YEAR = "P2"
ANSWER = "1"


def draw() -> Picture:
    picture = Picture(clocks_width(3))
    clocks(picture, [(9, 0), (3, 0), (12, 45)])
    return picture
