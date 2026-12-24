"""Calcul 6 : les retenues en colonnes, question 7b."""

from clay import Picture
from diagram_shapes import written_columns

ASKS = "41 − 16 in columns, nothing borrowed yet. What must the child do?"
YEAR = "P3"
ANSWER = "11"


def draw() -> Picture:
    picture = Picture(640)
    written_columns(picture, 41, 16, '−', result=' ?')
    return picture
