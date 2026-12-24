"""Calcul 6 : les retenues en colonnes, question 2b."""

from clay import Picture
from diagram_shapes import written_columns

ASKS = "58 + 26 in columns. Which digit goes under the units?"
YEAR = "P3"
ANSWER = "4"


def draw() -> Picture:
    picture = Picture(640)
    written_columns(picture, 58, 26, '+', result=' ?')
    return picture
