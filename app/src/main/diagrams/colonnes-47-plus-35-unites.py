"""Calcul 6 : les retenues en colonnes, question 2a."""

from clay import Picture
from diagram_shapes import written_columns

ASKS = "47 + 35 in columns. Which digit goes under the units?"
YEAR = "P3"
ANSWER = "2"


def draw() -> Picture:
    picture = Picture(640)
    written_columns(picture, 47, 35, '+', result=' ?')
    return picture
