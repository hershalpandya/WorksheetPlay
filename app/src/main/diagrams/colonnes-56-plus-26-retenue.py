"""Calcul 6 : les retenues en colonnes, question 3c."""

from clay import Picture
from diagram_shapes import written_columns

ASKS = "56 + 26 in columns, units written and 1 carried above the tens. Which digit goes under the tens?"
YEAR = "P3"
ANSWER = "8"


def draw() -> Picture:
    picture = Picture(640)
    written_columns(picture, 56, 26, '+', result='?2', carries={'D': '1'})
    return picture
