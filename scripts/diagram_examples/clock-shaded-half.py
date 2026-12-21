"""L'heure, question 4: a clay clock at half past, the first half of the hour shaded."""

from clay import Picture
from diagram_shapes import clay_clock

ASKS = (
    "A clock face cut into 2 equal halves from 12, the half from 12 to 6 shaded, the minute hand"
    " on 6: a half hour is 1 of 2 equal parts of the hour."
)
YEAR = "P3"
ANSWER = "1/2"


def draw() -> Picture:
    picture = Picture(720)
    clay_clock(picture, 360, 360, 320, hour=2, minute=30, shade=30)
    return picture
