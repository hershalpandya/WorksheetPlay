"""Calcul 6 : les retenues en colonnes, question 4c."""

from clay import Picture
from diagram_shapes import written_columns

ASKS = "416 + 357 in columns, nothing written yet. What is the result?"
YEAR = "P3"
ANSWER = "773"


def draw() -> Picture:
    picture = Picture(640)
    written_columns(picture, 416, 357, '+', result='???')
    return picture
