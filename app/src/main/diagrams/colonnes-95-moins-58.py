"""Calcul 6 : les retenues en colonnes, question 7e."""

from clay import Picture
from diagram_shapes import written_columns

ASKS = "95 − 58 in columns, nothing borrowed yet. What must the child do?"
YEAR = "P3"
ANSWER = "15"


def draw() -> Picture:
    picture = Picture(640)
    written_columns(picture, 95, 58, '−', result=' ?')
    return picture
