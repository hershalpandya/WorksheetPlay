"""Calcul 6 : les retenues en colonnes, question 1a."""

from clay import Picture
from diagram_shapes import written_columns

ASKS = "325 + 143 in columns. Nothing written yet. Which digit is written first?"
YEAR = "P3"
ANSWER = "8"


def draw() -> Picture:
    picture = Picture(640)
    written_columns(picture, 325, 143, '+', result='???')
    return picture
