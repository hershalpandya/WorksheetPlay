"""L'heure 8, question 8: horloges-05-00-05-15."""

from clay import Picture
from diagram_shapes import clocks, clocks_width

ASKS = "2 clocks side by side, tagged in order: 5:00, 5:15."
YEAR = "P3"
ANSWER = "15 minutes"


def draw() -> Picture:
    picture = Picture(clocks_width(2))
    clocks(picture, [(5, 0), (5, 15)])
    return picture
