"""French numbers up to 9999: the Belgian words for the voice, and the numbers a transcript says."""

import re
from dataclasses import dataclass

UNITS = dict(
    zip(
        ["un", "deux", "trois", "quatre", "cinq", "six", "sept", "huit", "neuf"],
        range(1, 10),
        strict=True,
    )
)
UNITS["une"] = 1
SMALL = UNITS | dict(
    zip(
        ["zéro", "dix", "onze", "douze", "treize", "quatorze", "quinze", "seize"],
        (0, *range(10, 17)),
        strict=True,
    )
)
TENS = {
    "vingt": 20,
    "trente": 30,
    "quarante": 40,
    "cinquante": 50,
    "soixante": 60,
    "septante": 70,
    "huitante": 80,
    "octante": 80,
    "nonante": 90,
}
BIG = ("cent", "cents", "mille")

# Thousands written with a no-break space: « 1 270 » is one number.
_GROUPED = r"(?<!\d)\d{1,3}(?:[\u00a0\u202f]\d{3})+(?!\d)"
# A whole number: not part of a word, a time (10:30), a decimal or a fraction.
_INTEGER = re.compile(rf"(?<!\w)(?<!\d[.,:/])(?:{_GROUPED}|\d+)(?!\w|[.,:/]\d)")
# The voice reads « 1 barre » as « un barre » in some takes.
_ONE_FEMININE = re.compile(
    r"(?<!\w)(?<!\d[.,:/\s])1(?=\s(?:barre|centaine|dizaine|plaque|unité)\b)"
)


def _belgian(number: int) -> str:
    thousands, rest = divmod(number, 1000)
    hundreds, rest = divmod(rest, 100)
    names = ("", "un", "deux", "trois", "quatre", "cinq", "six", "sept", "huit", "neuf")
    words = []
    if thousands:
        words.append("mille" if thousands == 1 else f"{names[thousands]} mille")
    if hundreds:
        words.append("cent" if hundreds == 1 else f"{names[hundreds]} cent")
    tens, unit = divmod(rest, 10)
    if tens in (7, 9):
        word = "septante" if tens == 7 else "nonante"
        words.append(word if not unit else f"{word}{' et ' if unit == 1 else '-'}{names[unit]}")
    return " ".join(words)


def spoken_numbers(text: str) -> str:
    """The words to speak: « 93 » becomes « nonante-trois » and « 1 barre » « une barre ».

    Of the other numbers, only those ending in 70–79 or 90–99 change.
    """

    def spoken(found: re.Match[str]) -> str:
        digits = re.sub(r"\s", "", found[0])
        number = int(digits)
        if digits.startswith("0") or number > 9999 or number % 100 // 10 not in (7, 9):
            return found[0]
        return _belgian(number)

    return _INTEGER.sub(spoken, _ONE_FEMININE.sub("une", text))


@dataclass(frozen=True)
class Number:
    value: int
    # How it was heard or written, hyphens as spaces.
    words: str
    # Said « soixante-dix » or « quatre-vingt-dix » where Belgians say septante and nonante.
    from_france: bool = False


class _Reader:
    def __init__(self, tokens: list[str]) -> None:
        self.tokens = tokens

    def at(self, index: int) -> str:
        return self.tokens[index] if index < len(self.tokens) else ""

    def small(self, i: int) -> tuple[int, int] | None:
        """0 to 19 from `i`, as (value, end)."""
        if self.at(i) == "dix" and self.at(i + 1) in ("sept", "huit", "neuf"):
            return 10 + UNITS[self.at(i + 1)], i + 2
        return (SMALL[self.at(i)], i + 1) if self.at(i) in SMALL else None

    def below_100(self, i: int) -> tuple[int, int, bool] | None:
        if self.at(i) == "quatre" and self.at(i + 1) in ("vingt", "vingts"):
            tens, end = 80, i + 2
        elif self.at(i) in TENS:
            tens, end = TENS[self.at(i)], i + 1
        else:
            found = self.small(i)
            return (*found, False) if found else None
        link = self.at(end) == "et" and self.at(end + 1) in ("un", "une", "onze")
        rest = self.small(end + link)
        # Only « soixante » and « quatre-vingt » go on past nine: « vingt, dix » is two numbers.
        if rest and 0 < rest[0] < (20 if tens == 60 or self.at(i) == "quatre" else 10):
            return tens + rest[0], rest[1], tens in (60, 80) and rest[0] >= 10
        return tens, end, False

    def tail(self, i: int, below: int) -> tuple[int, int, bool] | None:
        """What follows « cent » or « mille », unless it starts the next hundred or thousand."""
        link = self.at(i) == "et" and self.at(i + 1) in ("un", "une")
        found = (self.below_1000 if below > 100 else self.below_100)(i + link)
        if not found or not found[0] or self.at(found[1]) in BIG:
            return None
        return found

    def below_1000(self, i: int) -> tuple[int, int, bool] | None:
        if UNITS.get(self.at(i), 0) > 1 and self.at(i + 1) in ("cent", "cents"):
            value, end = UNITS[self.at(i)] * 100, i + 2
        elif self.at(i) == "cent":
            value, end = 100, i + 1
        else:
            return self.below_100(i)
        rest = self.tail(end, 100)
        return (value + rest[0], rest[1], rest[2]) if rest else (value, end, False)

    def number(self, i: int) -> tuple[int, int, bool] | None:
        lead = self.below_1000(i)
        if self.at(i) == "mille":
            value, end = 1000, i + 1
        elif lead and 1 < lead[0] < 10 and self.at(lead[1]) == "mille":
            value, end = lead[0] * 1000, lead[1] + 1
        else:
            return lead
        rest = self.tail(end, 1000)
        return (value + rest[0], rest[1], rest[2]) if rest else (value, end, False)


def read_numbers(text: str) -> list[str | Number]:
    """The words of a text in order, each number in words or digits read as one `Number`.

    Punctuation ends a number, so « cinq, six » stays two.
    """
    joined = re.sub(_GROUPED, lambda found: re.sub(r"\s", "", found[0]), text.lower())
    # Digits stand apart from letters: « P1 » is said « p un ».
    reader = _Reader(re.findall(r"\d+|[^\W\d]+|[^\w\s-]", joined))
    found: list[str | Number] = []
    i = 0
    while i < len(reader.tokens):
        token = reader.tokens[i]
        if token.isdecimal():
            # « 00 » is read « zéro zéro »: a leading zero is said on its own.
            zeros = len(token) - len(token.lstrip("0") or "0")
            found += [Number(0, "0")] * zeros
            found.append(Number(int(token), token))
        elif read := reader.number(i):
            value, end, from_france = read
            found.append(Number(value, " ".join(reader.tokens[i:end]), from_france))
            i = end
            continue
        elif token[0].isalnum() or token[0] == "_":
            found.append(token)
        i += 1
    return found


def said_numbers(text: str) -> list[int]:
    return [item.value for item in read_numbers(text) if isinstance(item, Number)]


def france_forms(text: str) -> list[str]:
    """The numbers of a text said the way France says 70–79 and 90–99."""
    return [n.words for n in read_numbers(text) if isinstance(n, Number) and n.from_france]
