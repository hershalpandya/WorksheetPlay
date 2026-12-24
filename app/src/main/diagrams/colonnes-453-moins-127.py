"""Calcul 6 : les retenues en colonnes, question 9a."""

from clay import Picture
from diagram_shapes import written_columns

ASKS = "453 − 127 in columns, nothing written yet. What is the result?"
YEAR = "P3"
ANSWER = "326"


def draw() -> Picture:
    picture = Picture(640)
    written_columns(picture, 453, 127, '−', result='???')
    return picture
