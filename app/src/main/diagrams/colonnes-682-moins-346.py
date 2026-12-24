"""Calcul 6 : les retenues en colonnes, question 9b."""

from clay import Picture
from diagram_shapes import written_columns

ASKS = "682 − 346 in columns, nothing written yet. What is the result?"
YEAR = "P3"
ANSWER = "336"


def draw() -> Picture:
    picture = Picture(640)
    written_columns(picture, 682, 346, '−', result='???')
    return picture
