"""Calcul 6 : les retenues en colonnes, question 3b."""

from clay import Picture
from diagram_shapes import written_columns

ASKS = "29 + 47 in columns, units written and 1 carried above the tens. Which digit goes under the tens?"
YEAR = "P3"
ANSWER = "7"


def draw() -> Picture:
    picture = Picture(640)
    written_columns(picture, 29, 47, '+', result='?6', carries={'D': '1'})
    return picture
