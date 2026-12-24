"""Calcul 6 : les retenues en colonnes, question 4e."""

from clay import Picture
from diagram_shapes import written_columns

ASKS = "139 + 452 in columns, nothing written yet. What is the result?"
YEAR = "P3"
ANSWER = "591"


def draw() -> Picture:
    picture = Picture(640)
    written_columns(picture, 139, 452, '+', result='???')
    return picture
