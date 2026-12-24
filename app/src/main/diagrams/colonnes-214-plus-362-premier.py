"""Calcul 6 : les retenues en colonnes, question 1b."""

from clay import Picture
from diagram_shapes import written_columns

ASKS = "214 + 362 in columns. Nothing written yet. Which digit is written first?"
YEAR = "P3"
ANSWER = "6"


def draw() -> Picture:
    picture = Picture(640)
    written_columns(picture, 214, 362, '+', result='???')
    return picture
