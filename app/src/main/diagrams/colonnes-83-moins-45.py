"""Calcul 6 : les retenues en colonnes, question 7d."""

from clay import Picture
from diagram_shapes import written_columns

ASKS = "83 − 45 in columns, nothing borrowed yet. What must the child do?"
YEAR = "P3"
ANSWER = "13"


def draw() -> Picture:
    picture = Picture(640)
    written_columns(picture, 83, 45, '−', result=' ?')
    return picture
