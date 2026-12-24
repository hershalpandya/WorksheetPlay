"""A place-value table with one figure to fill."""

from clay import Picture
from diagram_shapes import table

ASKS = "A place-value table headed C, D, U: 3 hundreds, ? tens, 5 ones, for the number 365 the prompt says."
YEAR = "P3"
ANSWER = "6"


def draw() -> Picture:
    picture = Picture(620)
    cells = (("C", "D", "U"), ("3", "?", "5"))
    table(picture, 40, 220, cells, width=180, height=140)
    return picture
