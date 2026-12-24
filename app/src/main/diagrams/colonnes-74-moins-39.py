"""Calcul 6 : les retenues en colonnes, question 7c."""

from clay import Picture
from diagram_shapes import written_columns

ASKS = "74 − 39 in columns, nothing borrowed yet. What must the child do?"
YEAR = "P3"
ANSWER = "14"


def draw() -> Picture:
    picture = Picture(640)
    written_columns(picture, 74, 39, '−', result=' ?')
    return picture
