"""Calcul 6 : les retenues en colonnes, question 10b."""

from clay import Picture
from diagram_shapes import written_columns

ASKS = "462 − 128 in columns with the wrong result 344. What must the child do to correct it?"
YEAR = "P3"
ANSWER = "Enlever une dizaine"


def draw() -> Picture:
    picture = Picture(640)
    written_columns(picture, 462, 128, '−', result='344', mistake=True)
    return picture
