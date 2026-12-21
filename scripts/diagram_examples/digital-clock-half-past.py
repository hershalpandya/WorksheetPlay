"""L'heure, question 7: a digital clock showing 15:30, read as a time in words."""

from clay import Picture
from diagram_shapes import digital_clock

ASKS = "A digital clock whose screen reads 15:30: the child says the time in words."
YEAR = "P3"
# The words for the time, which no label spells. If the question asked for the digits instead,
# the answer "15:30" would still pass: a display is what is read.
ANSWER = "trois heures et demie"


def draw() -> Picture:
    picture = Picture(720)
    digital_clock(picture, 360, 360, 15, 30, width=640)
    return picture
