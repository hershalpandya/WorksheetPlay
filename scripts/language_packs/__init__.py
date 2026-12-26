"""The contract every language pack fills: what the tools know about one language.

Each module in this package (`fr`, `nl`, `en`) holds everything about its language in one place
and exports it as `LANGUAGE`: the names a parent may give it, its typography rules, its
read-aloud voices by regional locale and its plural rule. `french_numbers` is a helper of `fr`.
`languages.py` lists the packs and is the only module other tools ask; adding a language is one new
pack plus one line there.
"""

import difflib
import re
import unicodedata
from collections import Counter
from collections.abc import Callable, Iterable, Iterator, Mapping
from dataclasses import dataclass, field
from typing import Any


def normalized_words(text: str) -> list[str]:
    """Lowercase word tokens with typographic apostrophes normalized."""
    return re.findall(r"[\w']+", text.lower().replace("’", "'"))


_normalized_words = normalized_words

# Digits and maths symbols a voice may read in the wrong language even when every word around them
# is right (#285: « 5 + 5 + 5 = 15. Quelle multiplication fait 15 ? » came out as English numbers).
NUMBER_OR_SYMBOL = re.compile(r"[0-9×÷=+−/]")
DIGIT = re.compile(r"[0-9]")
# `languageCheck.check` of a record made with the spoken-words prompt (numbers and symbols as words).
SPOKEN_WORDS_CHECK = "spoken-words-v2"


_LANGUAGE_NAMES = {
    "fr": "fr", "french": "fr", "français": "fr", "francais": "fr",
    "nl": "nl", "dutch": "nl", "nederlands": "nl", "flemish": "nl", "vlaams": "nl",
    "en": "en", "english": "en",
}  # fmt: skip


def language_code(raw: str | None) -> str:
    """Primary BCP-47 subtag for a model's language answer, which may be a name (« Dutch »)."""
    value = (raw or "").strip().casefold().replace("_", "-")
    if not value:
        return ""
    primary = value.split("-")[0]
    return _LANGUAGE_NAMES.get(value, _LANGUAGE_NAMES.get(primary, primary))


def needs_number_check(text: str) -> bool:
    """Whether a clip's text holds a digit or maths symbol, so it needs the spoken-words check."""
    return NUMBER_OR_SYMBOL.search(text) is not None


def _long_words(text: str) -> list[str]:
    """Words of four letters or more without accents: numbers and short words vary by spelling."""
    plain = unicodedata.normalize("NFKD", text.casefold().replace("œ", "oe"))
    letters = "".join(char for char in plain if not unicodedata.combining(char))
    return [word for word in re.findall(r"[a-z]+", letters) if len(word) >= 4]


def unheard_sentence(expected_text: str, heard_text: str) -> str | None:
    """The first sentence of a clip's text whose transcript lacks half its words or more, if any.

    Catches a clip that says another clip's sentence or stops before its last one (#285: a live
    batch cut at a pause inside a text shifted its neighbours by one). Close spellings count as
    heard, and a sentence with fewer than two long words is too short to judge.
    """
    heard = _long_words(heard_text)

    def was_heard(word: str) -> bool:
        return any(difflib.SequenceMatcher(None, word, other).ratio() >= 0.7 for other in heard)

    for sentence in re.split(r"(?<=[.?!])\s+", expected_text):
        words = _long_words(sentence)
        if len(words) >= 2 and sum(map(was_heard, words)) * 2 <= len(words):
            return sentence
    return None


@dataclass(frozen=True)
class SpeechLanguage:
    """Everything `read_aloud.py` needs to voice and check clips in one regional language."""

    locale: str
    # BCP-47 code sent to speech engines as a parameter, never as prompt text (#264).
    speech_code: str
    # Sent as a speech_metadata annotation, never as text: TTS reads every word it is sent.
    style: str
    # Text that tells the voice how to speak instead of being what the child hears (#137).
    voice_instruction: re.Pattern[str]
    transcribe_prompt: str
    # The line before each clip in a transcription request, numbered from 1.
    clip_heading: str
    # How a worked example starts; its inner pause would mislead the batch cut.
    worked_example: str
    # The marker the transcription prompt asks for when a clip has noise or extra speech.
    problem_marker: str
    # Lowercase words, numbers as digits and spelling differences that sound alike removed.
    comparable: Callable[[str], str]
    # Spellings a transcript cannot tell apart; accepted as the same sound.
    homophones: tuple[frozenset[str], ...]
    # Target word -> distinct other-language transcripts produced when spoken in the wrong language.
    lookalikes: Mapping[str, frozenset[str]]
    # Words that must not be trusted to a lone-word transcript without language verification.
    risky_alone: frozenset[str]
    # Short natural phrase in the target language used to anchor stubborn lone words (--carrier).
    carrier_prefix: str
    # Spoken small number -> digits, compounds written with a space (« dix sept »).
    number_words: Mapping[str, str] = field(default_factory=dict)
    # The words to send to the voice; the displayed and saved text stays as it is.
    spoken_text: Callable[[str], str] = str
    # Every number a text says, for a pack that reads more than `number_words` up to 20.
    said_numbers: Callable[[str], list[int]] | None = None
    # The numbers said in a form this locale does not use (France's « soixante-dix » in Belgium).
    foreign_numbers: Callable[[str], list[str]] | None = None

    @property
    def primary_language(self) -> str:
        """Primary BCP-47 language subtag for speech verification (e.g. 'fr', 'nl', 'en')."""
        return self.speech_code.split("-")[0].casefold()

    def homophone_match(self, expected: str, heard: str) -> tuple[str, str] | None:
        """Return the differing (expected_word, heard_word) pair when all differences are homophones."""
        expected_words = _normalized_words(expected)
        heard_words = _normalized_words(heard)
        if len(expected_words) != len(heard_words):
            return None
        diffs = [(ew, hw) for ew, hw in zip(expected_words, heard_words, strict=True) if ew != hw]
        if not diffs:
            return None
        for ew, hw in diffs:
            if not any(ew in group and hw in group for group in self.homophones):
                return None
        return diffs[0]

    def _numbers(self, text: str) -> Counter[int]:
        """How often each number from 2 up is said; 1 is also the article « un ».

        Without `said_numbers`, only the numbers up to 20 count.
        """
        # « 7/8 » is read « sept huitièmes »: only its first number is a number word.
        plain = re.sub(r"(\d+)\s*/\s*\d+", r"\1", text.casefold())
        if self.said_numbers is not None:
            return Counter(number for number in self.said_numbers(plain) if number >= 2)
        plain = plain.replace("-", " ")
        longest_first = sorted(self.number_words, key=len, reverse=True)
        plain = re.sub(
            rf"\b(?:{'|'.join(map(re.escape, longest_first))})\b",
            lambda match: self.number_words[match[0]],
            plain,
        )
        numbers = (int(digits) for digits in re.findall(r"\b\d+\b", plain))
        return Counter(number for number in numbers if 2 <= number <= 20)

    def changed_number(self, expected: str, heard: str) -> tuple[int, int] | None:
        """A number of the text that was heard as another one, as (expected, heard).

        Needs both a missing and an extra number, since transcripts drop or merge numbers too.
        """
        wanted, said = self._numbers(expected), self._numbers(heard)
        missing, extra = wanted - said, said - wanted
        return (min(missing), min(extra)) if missing and extra else None

    def same_numbers(self, expected: str, heard: str, reported: Iterable[str]) -> bool:
        """Whether numbers reported one by one are those of the text and all that was heard.

        Taking each one out of the transcript must leave no number behind.
        """
        spoken = sorted((word.casefold().replace("-", " ") for word in reported), key=len)
        rest = heard.casefold().replace("-", " ")
        for word in reversed(spoken):
            rest, found = re.subn(rf"(?<!\w){re.escape(word)}(?!\w)", " . ", rest, count=1)
            if not found:
                return False
        return not self._numbers(rest) and self._numbers(expected) == self._numbers(
            " . ".join(spoken)
        )

    def foreign_number(self, expected: str, heard: str) -> str | None:
        """A number heard in another locale's words, unless the text writes it that way."""
        if self.foreign_numbers is None:
            return None
        written = set(self.foreign_numbers(expected))
        return next((said for said in self.foreign_numbers(heard) if said not in written), None)

    def lookalike_finding(self, expected: str, heard: str) -> str | None:
        """Return a reason when `heard` contains a wrong-language look-alike for a word in `expected`."""
        expected_words = _normalized_words(expected)
        expected_set = set(expected_words)
        heard_words = _normalized_words(heard)
        for ew in expected_words:
            traps = self.lookalikes.get(ew)
            if not traps:
                continue
            for hw in heard_words:
                if hw in traps and hw not in expected_set:
                    return f"look-alike {hw!r} for {ew!r}"
        return None


def one_only_for_one(count: int) -> str:
    """Android's plural quantity for languages where only 1 is singular (« 0 points »)."""
    return "one" if count == 1 else "other"


@dataclass(frozen=True)
class Language:
    code: str
    # Lowercase names and codes a parent may write for this language, besides `code` itself.
    names: frozenset[str]
    # Findings about a game's text; None where the language has no rules a reader cannot see.
    typography: Callable[[Any], Iterator[str]] | None = None
    speech: Mapping[str, SpeechLanguage] = field(default_factory=dict)
    # The `<plurals>` quantity Android picks for a count, for the small counts the apps show.
    plural: Callable[[int], str] = one_only_for_one

    def typography_findings(self, game: Any) -> list[str]:
        return [] if self.typography is None else list(self.typography(game))

    def speech_for(self, locale: str) -> SpeechLanguage:
        try:
            return self.speech[locale]
        except KeyError:
            raise ValueError(f"Read-aloud has no speech language for {locale} yet") from None
