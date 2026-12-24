"""Calcul 6 : les retenues en colonnes, question 8d."""

from clay import Picture
from diagram_shapes import written_columns

ASKS = "76 − 38 in columns, one ten opened: tens digit struck and reduced, small 1 before the units. Which digit goes under the units?"
YEAR = "P3"
ANSWER = "8"


def draw() -> Picture:
    picture = Picture(640)
    written_columns(picture, 76, 38, '−', result=' ?', struck={'D': '6'}, tens=('U',))
    return picture
