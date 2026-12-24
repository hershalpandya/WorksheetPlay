"""Belgian French, as Petits Pas speaks it: names, typography and read-aloud voice."""

import re
from collections.abc import Iterator
from typing import Any

from typography import NBSP, NNBSP, match_findings

from language_packs import Language, SpeechLanguage
from language_packs.french_numbers import (
    Number,
    france_forms,
    read_numbers,
    said_numbers,
    spoken_numbers,
)

# Typography ------------------------------------------------------------------------------------

# The invisible characters a reader cannot verify by eye: U+202F before ; ! ?, U+00A0 before :
# and inside « », U+2019 apostrophes and « » instead of straight or curly quotes.
TYPOGRAPHY_RULES = [
    # A ; ! or ? needs U+202F before it, except after another ! or ?.
    (re.compile(f"(?<![{NNBSP}!?])[;!?]"), "use U+202F before {char}"),
    # A colon needs U+00A0 before it, except between digits (10:30).
    (re.compile(f"(?<![{NBSP}\\d]):|(?<=\\d):(?!\\d)"), "use U+00A0 before {char}"),
    (re.compile("«(?!\u00a0)"), "use U+00A0 after {char}"),
    (re.compile("(?<!\u00a0)»"), "use U+00A0 before {char}"),
    (re.compile("'"), "use the typographic apostrophe U+2019 for {char}"),
    (re.compile('["\u201c\u201d\u2018]'), "use « » with U+00A0 inside instead of {char}"),
]


def typography_findings(game: Any) -> Iterator[str]:
    return match_findings(game, TYPOGRAPHY_RULES)


# Read-aloud ------------------------------------------------------------------------------------

# The family chose Kore by ear; good French pronunciation matters, not the accent.
FRENCH_STYLE = "Parle doucement et distinctement, en bon français, à un enfant de six ans."
FRENCH_VOICE_INSTRUCTION = re.compile(
    r"\b(?:parle|lis|lit|dis|prononce)\b[^.!?]*\b(?:doucement|distinctement|lentement|seulement"
    r"|clairement|voix)\b|enfant de (?:six|6) ans|\bstyle\b",
    re.IGNORECASE,
)
FRENCH_TRANSCRIBE_PROMPT = (
    "Transcris mot pour mot chaque extrait audio français, séparément et dans l'ordre."
    " Écris les petits nombres en lettres. Si un extrait a du bruit, de la musique, une voix"
    " coupée ou deux phrases sans lien, ajoute à la fin de sa transcription [PROBLÈME: …]."
)
FRENCH_FRACTION_WORDS = {"2": "demi", "3": "tiers", "4": "quart", "8": "huitième"}
FRENCH_SINGULAR = {
    "demis": "demi",
    "quarts": "quart",
    "huitièmes": "huitième",
    "moitiés": "moitié",
    "ses": "ces",
}


def french_comparable(text: str) -> str:
    """Lowercase words, numbers up to 9999 as « #93# » whether written or said, « + − × = » as
    words, « 3/4 » as « 3 quart » and silent endings dropped, so a transcript matches any spelling
    that sounds the same: « trois quarts » matches « 3/4 », « elle » matches « elles ». A
    different word, a dropped « moins », a filled-in « … » blank or a cut still differs.

    « un » is also the article; a transcript that reads « 1 » for it matches too, which is safe.
    """
    text = re.sub(
        r"(\d+)\s*/\s*([2348])\b",
        lambda match: f"{match[1]} {FRENCH_FRACTION_WORDS[match[2]]}",
        text.lower().replace("’", "'"),
    )
    # « − » is said « moins »; a transcript may write it as a hyphen before a digit (« 5 - 3 »).
    text = re.sub(r"\u2212|(?<![\w-])[-\u2013](?=\s?\d)", " moins ", text)
    text = text.replace("+", " plus ").replace("=", " égale ").replace("×", " fois ")
    text = text.replace("î", "i").replace("û", "u")
    # Spaces dropped too: « bleu-vert » and « bleu vert » read alike. Numbers stay marked apart.
    return "".join(
        f"#{word.value}#"
        if isinstance(word, Number)
        else french_sound(FRENCH_SINGULAR.get(word, word))
        for word in read_numbers(text)
    )


def french_sound(word: str) -> str:
    """Drop the silent endings a transcript cannot hear: « elles » and « elle », « mangent » and
    « mange », « devrons » and « devront », « joué » and « jouer » sound the same."""
    for _ in range(2):  # « restent » and « reste » both become « rest »
        word = re.sub(r"(?<=\w\w)(ent|s|x|t|d|e)$", "", word)
    return re.sub(r"(er|ez|é)$", "é", word)


FRENCH_HOMOPHONES: tuple[frozenset[str], ...] = (
    frozenset({"a", "à", "as"}),
    frozenset({"et", "est", "es", "ai"}),
    frozenset({"ces", "ses", "c'est", "s'est", "sais", "sait"}),
    frozenset({"son", "sont"}),
    frozenset({"on", "ont"}),
    frozenset({"ou", "où"}),
    frozenset({"mes", "mais", "met", "mets"}),
    frozenset({"ce", "se"}),
    frozenset({"la", "là", "l'a", "l'as"}),
    frozenset({"peu", "peux", "peut"}),
    frozenset({"verra", "verras", "verrai"}),
    frozenset({"irai", "irais", "irez"}),
    frozenset({"chante", "chantes", "chantent"}),
    frozenset({"elle", "elles"}),
    frozenset({"il", "ils"}),
    frozenset({"demi", "demis"}),
    frozenset({"quart", "quarts"}),
    frozenset({"huitième", "huitièmes"}),
    frozenset({"moitié", "moitiés"}),
)
# Only distinct non-French spellings produced when read in another language (never map word -> {word}).
FRENCH_LOOKALIKES: dict[str, frozenset[str]] = {
    "elles": frozenset({"else", "els", "l's", "ls"}),
    "elle": frozenset({"el", "ale", "ell"}),
    "est": frozenset({"it's", "its", "east"}),
    "il": frozenset({"ill", "eel", "isle"}),
    "ils": frozenset({"eels", "ills", "isles"}),
    "tu": frozenset({"to", "two", "too", "chew"}),
    "a": frozenset({"uh", "ah"}),
    "et": frozenset({"eight", "eh", "ate"}),
    "vont": frozenset({"want", "won't"}),
    "as": frozenset({"ass", "us"}),
    "pour": frozenset({"poor"}),
    "jour": frozenset({"your"}),
}
FRENCH_RISKY_ALONE: frozenset[str] = frozenset(
    {
        "je",
        "tu",
        "il",
        "elle",
        "on",
        "nous",
        "vous",
        "ils",
        "elles",
        "est",
        "es",
        "et",
        "a",
        "as",
        "à",
        "ou",
        "où",
        "en",
        "un",
        "une",
        "son",
        "sont",
        "ont",
        "vont",
        "font",
        "dire",
        "pour",
        "pain",
        "main",
        "chat",
        "fin",
        "vent",
        "ton",
    }
)


FRENCH = SpeechLanguage(
    locale="fr-BE",
    speech_code="fr-FR",
    style=FRENCH_STYLE,
    voice_instruction=FRENCH_VOICE_INSTRUCTION,
    transcribe_prompt=FRENCH_TRANSCRIBE_PROMPT,
    clip_heading="Extrait {number} :",
    worked_example="Exemple",
    problem_marker="PROBLÈME",
    comparable=french_comparable,
    homophones=FRENCH_HOMOPHONES,
    lookalikes=FRENCH_LOOKALIKES,
    risky_alone=FRENCH_RISKY_ALONE,
    carrier_prefix="Bonjour, les amis.",
    spoken_text=spoken_numbers,
    said_numbers=said_numbers,
    foreign_numbers=france_forms,
)


def french_plural(count: int) -> str:
    """French counts 0 as singular, as CLDR's `one`: « 0 point », « 2 points »."""
    return "one" if count in (0, 1) else "other"


LANGUAGE = Language(
    "fr",
    frozenset({"french", "français", "francais"}),
    typography_findings,
    {FRENCH.locale: FRENCH},
    french_plural,
)
