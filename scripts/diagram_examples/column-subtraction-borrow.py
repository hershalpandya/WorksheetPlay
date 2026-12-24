"""Borrowing by emprunt: 52 − 27."""

from clay import Picture
from diagram_shapes import written_columns

ASKS = "52 − 27 in columns: the 5 tens struck through and 4 written above, a small 1 before the 2. Which digit goes in the units?"
YEAR = "P2"
ANSWER = "5"


def draw() -> Picture:
    picture = Picture(640)
    written_columns(picture, 52, 27, "−", result=" ?", struck={"D": "4"}, tens=("U",))
    return picture
