"""Calcul 6 : les retenues en colonnes, question 10c."""

from clay import Picture
from diagram_shapes import written_columns

ASKS = "358 + 426 in columns with the wrong result 794. What must the child do to correct it?"
YEAR = "P3"
ANSWER = "Enlever une dizaine"


def draw() -> Picture:
    picture = Picture(640)
    written_columns(picture, 358, 426, '+', result='794', mistake=True)
    return picture
