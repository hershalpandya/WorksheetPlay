"""Borrowing twice, across a zero: 302 − 145."""

from clay import Picture
from diagram_shapes import written_columns

ASKS = "302 − 145 in columns, both exchanges shown and the units written. Which digit goes in the tens?"
YEAR = "P3"
ANSWER = "5"


def draw() -> Picture:
    picture = Picture(640)
    written_columns(
        picture, 302, 145, "−", result=" ?7", struck={"C": "2", "D": "9"}, tens=("D", "U")
    )
    return picture
