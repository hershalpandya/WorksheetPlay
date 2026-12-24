"""Calcul 6 : les retenues en colonnes, question 7a."""

from clay import Picture
from diagram_shapes import written_columns

ASKS = "52 − 27 in columns, nothing borrowed yet. What must the child do?"
YEAR = "P3"
ANSWER = "12"


def draw() -> Picture:
    picture = Picture(640)
    written_columns(picture, 52, 27, '−', result=' ?')
    return picture
