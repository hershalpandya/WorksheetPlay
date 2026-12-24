"""Calcul 6 : les retenues en colonnes, question 9d."""

from clay import Picture
from diagram_shapes import written_columns

ASKS = "893 − 457 in columns, nothing written yet. What is the result?"
YEAR = "P3"
ANSWER = "436"


def draw() -> Picture:
    picture = Picture(640)
    written_columns(picture, 893, 457, '−', result='???')
    return picture
