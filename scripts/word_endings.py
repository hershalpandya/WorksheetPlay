"""Word endings written with a hyphen (« -eau »): spelled out by the voice, and checked by ear.

A voice that reads « -eau » as one sound teaches nothing about spelling: -eau, -au and -o sound the
same. The displayed text stays as it is; only the words sent to the voice change.
"""

import re

ENDING = re.compile(r"(?<![\w-])-([^\W\d_]{2,5})(?![\w-])")


def spell_endings(text: str) -> str:
    """The words to speak: « -al devient -aux. » becomes « A, L, devient A, U, X. »."""

    def spelled(found: re.Match[str]) -> str:
        letters = ", ".join(found[1].upper())
        goes_on = re.match(r"\s\w", text[found.end() :])
        return f"{letters}," if goes_on else letters

    return ENDING.sub(spelled, text)


def _spelled_runs(heard: str) -> list[str]:
    """Letters heard one by one: « a u x », « A-U-X » and « AUX » are all the run « aux »."""
    runs: list[str] = []
    joined = False
    for word in re.findall(r"[^\W\d_]+", heard):
        if len(word) == 1 or word.isupper():
            if joined:
                runs[-1] += word.lower()
            else:
                runs.append(word.lower())
            joined = True
        else:
            joined = False
    return runs


def unspelled_ending(text: str, heard: str) -> str | None:
    """The first ending of the text whose letters were not heard one by one, in order."""
    runs = _spelled_runs(heard)
    at, place = 0, 0
    for ending in ENDING.findall(text):
        while at < len(runs):
            found = runs[at].find(ending.lower(), place)
            # « E, A, U » holds the letters of « -au », but it is another ending.
            other = found > 0 and runs[at][found - 1 :].startswith("eau")
            if found >= 0 and not other:
                place = found + len(ending)
                break
            at, place = at + 1, 0
        else:
            return f"-{ending}"
    return None
