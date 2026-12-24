"""Calcul 6 : les retenues en colonnes, question 9c."""

from clay import Picture
from diagram_shapes import written_columns

ASKS = "764 − 238 in columns, nothing written yet. What is the result?"
YEAR = "P3"
ANSWER = "526"


def draw() -> Picture:
    picture = Picture(640)
    written_columns(picture, 764, 238, '−', result='???')
    return picture
