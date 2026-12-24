"""Calcul 6 : les retenues en colonnes, question 5c."""

from clay import Picture
from diagram_shapes import written_columns

ASKS = "471 + 356 in columns, nothing written yet. What is the result?"
YEAR = "P3"
ANSWER = "827"


def draw() -> Picture:
    picture = Picture(640)
    written_columns(picture, 471, 356, '+', result='???')
    return picture
