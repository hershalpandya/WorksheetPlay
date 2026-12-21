"""L'heure 8, question 8: horloges-04-00-04-30."""

from clay import Picture
from diagram_shapes import clocks, clocks_width

ASKS = "2 clocks side by side, tagged in order: 4:00, 4:30."
YEAR = "P3"
ANSWER = "30 minutes"


def draw() -> Picture:
    picture = Picture(clocks_width(2))
    clocks(picture, [(4, 0), (4, 30)])
    return picture
