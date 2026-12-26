"""Les nombres 3 : jusqu’à 100, question 4b."""

from clay import Picture
from diagram_shapes import table

ASKS = "A sign card: 82, ?, 28. Which sign goes between them?"
YEAR = "P2"
ANSWER = ">"


def draw() -> Picture:
    picture = Picture(490)
    table(picture, 50, 285, (("82", "?", "28"),), width=130, height=150)
    return picture
