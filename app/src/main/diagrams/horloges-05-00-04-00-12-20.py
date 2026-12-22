"""L'heure 3, question 2: horloges-05-00-04-00-12-20."""

from clay import Picture
from diagram_shapes import clocks, clocks_width

ASKS = "3 clocks side by side, tagged in order: 5:00, 4:00, 12:20."
YEAR = "P2"
ANSWER = "2"


def draw() -> Picture:
    picture = Picture(clocks_width(3))
    clocks(picture, [(5, 0), (4, 0), (12, 20)])
    return picture
