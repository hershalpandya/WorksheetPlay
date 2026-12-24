"""Calcul 6 : les retenues en colonnes, question 8e."""

from clay import Picture
from diagram_shapes import written_columns

ASKS = "82 − 33 in columns, one ten opened: tens digit struck and reduced, small 1 before the units. Which digit goes under the units?"
YEAR = "P3"
ANSWER = "9"


def draw() -> Picture:
    picture = Picture(640)
    written_columns(picture, 82, 33, '−', result=' ?', struck={'D': '7'}, tens=('U',))
    return picture
