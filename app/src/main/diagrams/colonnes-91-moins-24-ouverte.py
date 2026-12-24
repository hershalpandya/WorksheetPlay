"""Calcul 6 : les retenues en colonnes, question 8b."""

from clay import Picture
from diagram_shapes import written_columns

ASKS = "91 − 24 in columns, one ten opened: tens digit struck and reduced, small 1 before the units. Which digit goes under the units?"
YEAR = "P3"
ANSWER = "7"


def draw() -> Picture:
    picture = Picture(640)
    written_columns(picture, 91, 24, '−', result=' ?', struck={'D': '8'}, tens=('U',))
    return picture
