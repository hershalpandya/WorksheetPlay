"""Calcul 6 : les retenues en colonnes, question 3e."""

from clay import Picture
from diagram_shapes import written_columns

ASKS = "27 + 37 in columns, units written and 1 carried above the tens. Which digit goes under the tens?"
YEAR = "P3"
ANSWER = "6"


def draw() -> Picture:
    picture = Picture(640)
    written_columns(picture, 27, 37, '+', result='?4', carries={'D': '1'})
    return picture
