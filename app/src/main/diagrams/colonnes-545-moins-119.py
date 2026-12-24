"""Calcul 6 : les retenues en colonnes, question 9e."""

from clay import Picture
from diagram_shapes import written_columns

ASKS = "545 − 119 in columns, nothing written yet. What is the result?"
YEAR = "P3"
ANSWER = "426"


def draw() -> Picture:
    picture = Picture(640)
    written_columns(picture, 545, 119, '−', result='???')
    return picture
