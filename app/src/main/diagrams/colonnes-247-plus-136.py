"""Calcul 6 : les retenues en colonnes, question 4a."""

from clay import Picture
from diagram_shapes import written_columns

ASKS = "247 + 136 in columns, nothing written yet. What is the result?"
YEAR = "P3"
ANSWER = "383"


def draw() -> Picture:
    picture = Picture(640)
    written_columns(picture, 247, 136, '+', result='???')
    return picture
