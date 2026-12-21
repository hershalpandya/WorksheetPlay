"""L'heure, question 5: three clocks with a tag each, which one shows half past three?"""

from clay import Picture
from diagram_shapes import clocks, clocks_width

ASKS = (
    "Three full clocks side by side, tagged 1, 2 and 3: 3:00, 3:30 and 6:30. The child finds"
    " the clock that shows half past three by its tag."
)
YEAR = "P2"
# The tag of the right clock. The tags list every clock, so they may spell it.
ANSWER = "2"


def draw() -> Picture:
    picture = Picture(clocks_width(3, 210))
    clocks(picture, [(3, 0), (3, 30), (6, 30)], r=210)
    return picture
