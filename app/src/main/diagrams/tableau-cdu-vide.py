"""Calcul 5 : les centaines, question 3a."""

from clay import Picture
from diagram_shapes import table

ASKS = "An empty place-value table headed C, D, U with a ? in each cell."
YEAR = "P3"
ANSWER = "426"


def draw() -> Picture:
    picture = Picture(620)
    table(picture, 40, 220, (("C", "D", "U"), ("?", "?", "?")), width=180, height=140)
    return picture
