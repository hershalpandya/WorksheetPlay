"""Calcul 6 : les retenues en colonnes, question 4d."""

from clay import Picture
from diagram_shapes import written_columns

ASKS = "528 + 134 in columns, nothing written yet. What is the result?"
YEAR = "P3"
ANSWER = "662"


def draw() -> Picture:
    picture = Picture(640)
    written_columns(picture, 528, 134, '+', result='???')
    return picture
