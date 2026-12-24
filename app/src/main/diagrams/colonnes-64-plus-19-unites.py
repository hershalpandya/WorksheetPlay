"""Calcul 6 : les retenues en colonnes, question 2e."""

from clay import Picture
from diagram_shapes import written_columns

ASKS = "64 + 19 in columns. Which digit goes under the units?"
YEAR = "P3"
ANSWER = "3"


def draw() -> Picture:
    picture = Picture(640)
    written_columns(picture, 64, 19, '+', result=' ?')
    return picture
