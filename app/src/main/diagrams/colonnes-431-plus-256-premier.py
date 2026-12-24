"""Calcul 6 : les retenues en colonnes, question 1c."""

from clay import Picture
from diagram_shapes import written_columns

ASKS = "431 + 256 in columns. Nothing written yet. Which digit is written first?"
YEAR = "P3"
ANSWER = "7"


def draw() -> Picture:
    picture = Picture(640)
    written_columns(picture, 431, 256, '+', result='???')
    return picture
