"""L'heure 8, question 8: horloges-11-00-11-45."""

from clay import Picture
from diagram_shapes import clocks, clocks_width

ASKS = "2 clocks side by side, tagged in order: 11:00, 11:45."
YEAR = "P3"
ANSWER = "45 minutes"


def draw() -> Picture:
    picture = Picture(clocks_width(2))
    clocks(picture, [(11, 0), (11, 45)])
    return picture
