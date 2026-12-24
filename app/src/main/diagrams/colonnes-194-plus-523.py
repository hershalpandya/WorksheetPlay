"""Calcul 6 : les retenues en colonnes, question 5d."""

from clay import Picture
from diagram_shapes import written_columns

ASKS = "194 + 523 in columns, nothing written yet. What is the result?"
YEAR = "P3"
ANSWER = "717"


def draw() -> Picture:
    picture = Picture(640)
    written_columns(picture, 194, 523, '+', result='???')
    return picture
