"""L'heure 8, question 8: horloges-06-00-06-15."""

from clay import Picture
from diagram_shapes import clocks, clocks_width

ASKS = "2 clocks side by side, tagged in order: 6:00, 6:15."
YEAR = "P3"
ANSWER = "15 minutes"


def draw() -> Picture:
    picture = Picture(clocks_width(2))
    clocks(picture, [(6, 0), (6, 15)])
    return picture
