"""Calcul 6 : les retenues en colonnes, question 5a."""

from clay import Picture
from diagram_shapes import written_columns

ASKS = "263 + 154 in columns, nothing written yet. What is the result?"
YEAR = "P3"
ANSWER = "417"


def draw() -> Picture:
    picture = Picture(640)
    written_columns(picture, 263, 154, '+', result='???')
    return picture
