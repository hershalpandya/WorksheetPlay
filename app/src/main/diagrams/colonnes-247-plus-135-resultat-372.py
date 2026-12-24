"""Calcul 6 : les retenues en colonnes, question 10a."""

from clay import Picture
from diagram_shapes import written_columns

ASKS = "247 + 135 in columns with the wrong result 372. What must the child do to correct it?"
YEAR = "P3"
ANSWER = "Ajouter la retenue"


def draw() -> Picture:
    picture = Picture(640)
    written_columns(picture, 247, 135, '+', result='372', mistake=True)
    return picture
