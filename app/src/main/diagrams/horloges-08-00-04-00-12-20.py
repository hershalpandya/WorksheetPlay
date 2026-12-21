"""L'heure 2, question 4: horloges-08-00-04-00-12-20."""

from clay import Picture
from diagram_shapes import clocks, clocks_width

ASKS = "3 clocks side by side, tagged in order: 8:00, 4:00, 12:20."
YEAR = "P1"
ANSWER = "2"


def draw() -> Picture:
    picture = Picture(clocks_width(3))
    clocks(picture, [(8, 0), (4, 0), (12, 20)])
    return picture
