"""Calcul 6 : les retenues en colonnes, question 2c."""

from clay import Picture
from diagram_shapes import written_columns

ASKS = "36 + 48 in columns. Which digit goes under the units?"
YEAR = "P3"
ANSWER = "4"


def draw() -> Picture:
    picture = Picture(640)
    written_columns(picture, 36, 48, '+', result=' ?')
    return picture
