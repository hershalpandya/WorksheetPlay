"""Calcul 6 : les retenues en colonnes, question 4b."""

from clay import Picture
from diagram_shapes import written_columns

ASKS = "325 + 248 in columns, nothing written yet. What is the result?"
YEAR = "P3"
ANSWER = "573"


def draw() -> Picture:
    picture = Picture(640)
    written_columns(picture, 325, 248, '+', result='???')
    return picture
