"""Calcul 6 : les retenues en colonnes, question 3d."""

from clay import Picture
from diagram_shapes import written_columns

ASKS = "18 + 75 in columns, units written and 1 carried above the tens. Which digit goes under the tens?"
YEAR = "P3"
ANSWER = "9"


def draw() -> Picture:
    picture = Picture(640)
    written_columns(picture, 18, 75, '+', result='?3', carries={'D': '1'})
    return picture
