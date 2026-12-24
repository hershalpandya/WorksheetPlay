"""Calcul 6 : les retenues en colonnes, question 5b."""

from clay import Picture
from diagram_shapes import written_columns

ASKS = "382 + 245 in columns, nothing written yet. What is the result?"
YEAR = "P3"
ANSWER = "627"


def draw() -> Picture:
    picture = Picture(640)
    written_columns(picture, 382, 245, '+', result='???')
    return picture
