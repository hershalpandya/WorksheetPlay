"""An addition partly done: 47 + 35, the ten carried."""

from clay import Picture
from diagram_shapes import written_columns

ASKS = "47 + 35 in columns: the units digit 2 is written and 1 carried above the tens. Which digit goes in the tens?"
YEAR = "P2"
ANSWER = "8"


def draw() -> Picture:
    picture = Picture(640)
    written_columns(picture, 47, 35, "+", result="?2", carries={"D": "1"})
    return picture
