"""Calcul 6 : les retenues en colonnes, question 8a."""

from clay import Picture
from diagram_shapes import written_columns

ASKS = "64 − 28 in columns, one ten opened: tens digit struck and reduced, small 1 before the units. Which digit goes under the units?"
YEAR = "P3"
ANSWER = "6"


def draw() -> Picture:
    picture = Picture(640)
    written_columns(picture, 64, 28, '−', result=' ?', struck={'D': '5'}, tens=('U',))
    return picture
