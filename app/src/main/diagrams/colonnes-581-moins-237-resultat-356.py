"""Calcul 6 : les retenues en colonnes, question 10d."""

from clay import Picture
from diagram_shapes import written_columns

ASKS = "581 − 237 in columns with the wrong result 356. What must the child do to correct it?"
YEAR = "P3"
ANSWER = "Ouvrir une dizaine"


def draw() -> Picture:
    picture = Picture(640)
    written_columns(picture, 581, 237, '−', result='356', mistake=True)
    return picture
