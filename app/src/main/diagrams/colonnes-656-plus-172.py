"""Calcul 6 : les retenues en colonnes, question 5e."""

from clay import Picture
from diagram_shapes import written_columns

ASKS = "656 + 172 in columns, nothing written yet. What is the result?"
YEAR = "P3"
ANSWER = "828"


def draw() -> Picture:
    picture = Picture(640)
    written_columns(picture, 656, 172, '+', result='???')
    return picture
