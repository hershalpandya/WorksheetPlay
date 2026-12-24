"""Calcul 6 : les retenues en colonnes, question 10e."""

from clay import Picture
from diagram_shapes import written_columns

ASKS = "619 + 254 in columns with the wrong result 863. What must the child do to correct it?"
YEAR = "P3"
ANSWER = "Ajouter la retenue"


def draw() -> Picture:
    picture = Picture(640)
    written_columns(picture, 619, 254, '+', result='863', mistake=True)
    return picture
