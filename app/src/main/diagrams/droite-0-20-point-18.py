"""Les nombres 2 : chacun à sa place, question 9c."""

from clay import Picture
from diagram_shapes import number_line

ASKS = "A number line from 0 to 20 with a green dot on 18. Is the dot nearer to 0, 10 or 20?"
YEAR = "P1"
ANSWER = "près de 20"


def draw() -> Picture:
    picture = Picture(1600)
    number_line(picture, 0, 20, step=5, minor=1, mark=18)
    return picture
