#!/usr/bin/env python3
"""Play AppForKids games on the emulator against their definitions.

One maintained player for every game-creation run: it opens each game through the installed app,
answers from the definition and checks what the screen and the read-aloud log show.

    scripts/test-devices.sh locked -- python3 scripts/play_games.py --app petits-pas \\
        --evidence DIR [--package PKG] [--questions 3,7] [--forms 3b,7a] [--rounds N] [--silent] \\
        GAME...

GAME is a bundled game id or a path to a definition JSON. The app's labels come from its own
strings (``AppStrings``), its package from the app registry: the ``.coverage`` build by default,
``--build preview`` for the preview build, ``--package`` for anything else.

Full play (the default) covers the story, instructions and worked example, then each question
(tap-to-choose), pair (matching) or card (sorting) answered wrong once first where a wrong try is
possible, then right, with the retry hint, the correct feedback and the points after each, the
completion message and story ending, the best score on the card after returning to the
catalogue, and a replay that starts at zero. Every 🔊 is tapped and the clip that starts must be
the recording of that exact text (the ReadAloud log against the audio manifest). Every year reads
the hint and the correct feedback by itself, and a message without a recording stays silent. In P3
and later games the other 🔊 are dimmed for 15 seconds after their text appears, so the player
waits for them, while the feedback's 🔊 must be enabled at once (docs/read-aloud.md, A23). That is
only tested with ``--speaker-wait``: without it, the player turns the wait off. The parents'
automatic audio setting must be on, as it starts.

``--silent`` skips every 🔊 and clip check, for games before their recording.

``--questions 3,7`` replays after a late fix: only those questions get the wrong try, hint and 🔊
checks; every other question is answered right at once. ``--forms 3b,7a`` keeps starting new rounds
until each requested form was shown (at most ``--rounds``) and checks those forms thoroughly; a form
never shown is a failure. Matching and sorting games have one board per round, so their forms are
bare set letters (``--forms b``); ``--questions`` is not supported there.

Screens are read by one helper that stays running (``screen_reader``) and the log by one running
``logcat``; ``--plain-adb`` makes a new adb call for each read, and a helper that cannot be built or
stops falls back to ``uiautomator dump`` by itself.

The phone must be in airplane mode with media volume 0; the player refuses to run otherwise and
never changes the volume. It writes screenshots and ``result.json`` to ``--evidence``, prints one
line per game and exits 1 when any game has a problem.
"""

import argparse
import json
import re
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from collections.abc import Callable, Collection, Iterable, Sequence
from contextlib import nullcontext
from dataclasses import dataclass, field
from functools import partial
from pathlib import Path
from typing import Any

import smoke_test
from app_registry import AppProfile, default_app_id, registry
from game_format import completion_message
from installed_app import InstalledApp, spaced
from log_stream import LogStream

# ---------------------------------------------------------------------------------------------
# Pure logic: no adb, no device. Unit-tested in tests/test_play_games.py.
# ---------------------------------------------------------------------------------------------

FORM_LETTERS = "abcde"
# P1 and P2 read the instructions by themselves and their 🔊 never wait.
AUTOMATIC_YEARS = ("P1", "P2")
SPEAKER_DELAY_SECONDS = 15
# A form request with no round limit gets this many rounds to see every requested form.
DEFAULT_FORM_ROUNDS = 30
BUILDS = ("coverage", "preview")
KINDS = ("tap-to-choose", "matching", "sorting")
# The test child, added on the first run; the app keeps nothing about it but its results.
CHILD = "Zoe"
MARKERS = ("● ", "✓ ")
ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / "app/src/main/assets/art"
PICTURE_MATCH = Path(__file__).with_name("picture_match.py")


@dataclass(frozen=True, order=True)
class FormId:
    """One form of a game: a question (1-based) and which of its forms (0 is the question itself).

    A matching or sorting game has one board per round: its question is 0 and its forms are the
    sets of pairs or cards, so ``FormId(0, 1)`` is written « b ».
    """

    question: int
    index: int

    @property
    def label(self) -> str:
        return (str(self.question) if self.question else "") + FORM_LETTERS[self.index]


def parse_form(text: str) -> FormId:
    """« 3b » is the second form of question 3; « b » is the second set of a board game."""
    found = re.fullmatch(r"(\d*)([a-e])", text.strip())
    if found is None:
        raise ValueError(f"Not a form: {text!r} (write a question and a letter, such as 3b)")
    question = int(found[1]) if found[1] else 0
    if found[1] and question < 1:
        raise ValueError(f"Not a form: {text!r} (questions start at 1)")
    return FormId(question, FORM_LETTERS.index(found[2]))


@dataclass(frozen=True)
class Options:
    app: str
    evidence: Path
    games: tuple[str, ...]
    package: str | None = None
    build: str = "coverage"
    questions: frozenset[int] = frozenset()
    forms: frozenset[FormId] = frozenset()
    rounds: int | None = None
    silent: bool = False
    speaker_wait: bool = False
    timings: bool = False
    plain_adb: bool = False


def parse_args(argv: Sequence[str] | None = None) -> Options:
    parser = argparse.ArgumentParser(
        prog="play_games.py",
        description="Play AppForKids games on the emulator against their definitions.",
        epilog="Run it under scripts/test-devices.sh locked -- … on a muted, offline emulator.",
    )
    parser.add_argument("--app", default=default_app_id(), help="app ID (default: APPFORKIDS_APP)")
    parser.add_argument("--evidence", required=True, type=Path, help="folder for shots and result")
    parser.add_argument("--package", help="installed package (default: the app's --build)")
    parser.add_argument(
        "--build", choices=BUILDS, default="coverage", help="which installed build to play"
    )
    parser.add_argument("--questions", help="only test these questions thoroughly, such as 3,7")
    parser.add_argument("--forms", help="play rounds until these forms were shown: 3b,7a")
    parser.add_argument("--rounds", type=int, help="most rounds to play (default 1, or 30 --forms)")
    parser.add_argument("--silent", action="store_true", help="skip every 🔊 and clip check")
    parser.add_argument(
        "--speaker-wait",
        action="store_true",
        help="keep and check the 15 second wait of each 🔊 in P3 and later games (default: turn it "
        "off in the parents' area, to play faster)",
    )
    parser.add_argument("--timings", action="store_true", help="count adb calls and waits")
    parser.add_argument(
        "--plain-adb", action="store_true", help="a new adb call for each screen and log read"
    )
    parser.add_argument("games", nargs="+", metavar="GAME", help="a bundled game ID or a JSON path")
    args = parser.parse_args(argv)
    try:
        questions = frozenset(int(part) for part in (args.questions or "").split(",") if part)
        forms = frozenset(parse_form(part) for part in (args.forms or "").split(",") if part)
    except ValueError as error:
        parser.error(str(error))
    if any(question < 1 for question in questions):
        parser.error("--questions counts from 1")
    if args.rounds is not None and args.rounds < 1:
        parser.error("--rounds must be at least 1")
    return Options(
        app=args.app,
        evidence=args.evidence,
        games=tuple(args.games),
        package=args.package,
        build=args.build,
        questions=questions,
        forms=forms,
        rounds=args.rounds,
        silent=args.silent,
        speaker_wait=args.speaker_wait,
        timings=args.timings,
        plain_adb=args.plain_adb,
    )


def package_for(app: AppProfile, build: str, package: str | None) -> str:
    """The installed package to play: the one given, else the app's coverage or preview build."""
    if package:
        return package
    if build == "preview":
        return app.preview_application_id
    return f"{app.application_id}.coverage"


def max_rounds(options: Options) -> int:
    """Rounds to play at most: what was asked, else one, or enough to see requested forms."""
    if options.rounds is not None:
        return options.rounds
    return DEFAULT_FORM_ROUNDS if options.forms else 1


def series_title(app: AppProfile, game_id: str) -> str | None:
    """The title of the series containing ``game_id`` in ``series.json``, if any."""
    path = app.assets / "series.json"
    if not path.is_file():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    for series in data.get("series", ()):
        if game_id in series.get("games", ()):
            title = series.get("title")
            return str(title) if isinstance(title, str) and title else None
    return None


def resolve_game_path(reference: str, bundled: Path) -> Path:
    """A path to a definition when the reference is one, else the app's bundled game with that ID."""
    path = Path(reference)
    if reference.endswith(".json") or path.is_file():
        return path
    return bundled / f"{reference}.json"


def board_sets(game: dict[str, Any]) -> list[list[dict[str, Any]]]:
    """A matching game's sets of pairs or a sorting game's sets of cards, a round plays one."""
    first, more = (
        ("pairs", "pairVariations")
        if game["type"] == "matching"
        else (
            "items",
            "itemVariations",
        )
    )
    sets = [game[first]]
    for variation in game.get(more, ()):
        sets.append(variation[first] if isinstance(variation, dict) else variation)
    return sets


def question_forms(game: dict[str, Any], question: int) -> list[dict[str, Any]]:
    """Question number ``question`` (1-based) followed by its variations."""
    asked = game["questions"][question - 1]
    return [asked, *asked.get("variations", ())]


def form_counts(game: dict[str, Any]) -> dict[int, int]:
    """How many forms each question (or, under 0, the board's sets) has."""
    if game["type"] == "tap-to-choose":
        return {
            number: len(question_forms(game, number))
            for number in range(1, len(game["questions"]) + 1)
        }
    return {0: len(board_sets(game))}


def unsupported(game: dict[str, Any], questions: Iterable[int]) -> str | None:
    if game.get("type") not in KINDS:
        return f"game type {game.get('type')!r} is not one the player knows"
    if game["type"] != "tap-to-choose" and any(questions):
        return (
            f"--questions is not supported for {game['type']} games (one board a round): "
            "use --forms with set letters such as b"
        )
    return None


def validate_requests(game: dict[str, Any], focus: Focus) -> list[str]:
    """Problems with the requested questions and forms: none the game has, or the wrong kind."""
    refused = unsupported(game, focus.questions)
    if refused:
        return [refused]
    counts = form_counts(game)
    problems = []
    for question in sorted(focus.questions):
        if question not in counts:
            problems.append(f"question {question} does not exist ({len(counts)} questions)")
    for form in sorted(focus.forms):
        if form.question not in counts:
            if form.question == 0:
                what = "has questions: write the question number, such as 3b"
            else:
                what = "is a board game with no numbered questions: write the set letter alone"
            problems.append(f"form {form.label}: the game {what}")
        elif form.index >= counts[form.question]:
            problems.append(f"form {form.label} does not exist ({counts[form.question]} forms)")
    return problems


@dataclass(frozen=True)
class Focus:
    """Which questions, forms or boards get the thorough treatment; none named means all."""

    questions: frozenset[int] = frozenset()
    forms: frozenset[FormId] = frozenset()

    @property
    def subset(self) -> bool:
        return bool(self.questions or self.forms)

    def thorough(self, question: int, index: int) -> bool:
        """Whether this form, shown at this question, gets the wrong try, hint and 🔊 checks."""
        return (
            not self.subset or question in self.questions or FormId(question, index) in self.forms
        )


@dataclass
class FormTracker:
    """Which of the requested forms rounds have shown so far."""

    requested: frozenset[FormId]
    seen: set[FormId] = field(default_factory=set)

    def record(self, forms: Iterable[FormId]) -> None:
        self.seen.update(forms)

    def missing(self) -> list[FormId]:
        return sorted(self.requested - self.seen)

    def another_round(self, played: int, limit: int) -> bool:
        """Start another round: while requested forms are missing, or up to the round limit."""
        if played >= limit:
            return False
        return bool(self.missing()) if self.requested else True


def slot_points(wrong_tries: int) -> int:
    """A question, pair or card scores 2 on the first try, 1 on the second, then 0 (ADR 0007)."""
    return max(0, 2 - wrong_tries)


def expected_score(wrong_tries: Sequence[int]) -> int:
    return sum(slot_points(tries) for tries in wrong_tries)


def pair_wrong_tries(position: int, count: int, thorough: bool) -> int:
    """Pair ``position`` (1-based) can only be got wrong while another right tile is left."""
    return 1 if thorough and position < count else 0


def maximum_score(count: int) -> int:
    return 2 * count


def delayed_speakers(year: str) -> bool:
    """P3 and later games keep their instructions silent and, unless a parent turns the wait off,
    dim each 🔊 for 15 seconds, except the one of the message after a choice."""
    return year not in AUTOMATIC_YEARS


def delay_problem(delayed: bool, enabled_at_first_look: bool, seconds_shown: float) -> str | None:
    """A 🔊 of a P3+ screen that is already enabled well before its 15 seconds are up."""
    if delayed and enabled_at_first_look and seconds_shown < SPEAKER_DELAY_SECONDS - 5:
        return (
            f"🔊 was enabled {seconds_shown:.0f} s after its text appeared, "
            f"expected a {SPEAKER_DELAY_SECONDS} s wait"
        )
    return None


def unlock_wait(tapped_at: float | None, now: float) -> float:
    """How long a dimmed 🔊 is certainly still dimmed: until 15 s after the tap that showed it.

    Its text appeared after that tap, so reading the screen before then tells nothing new."""
    if tapped_at is None:
        return 0.0
    return max(0.0, tapped_at + SPEAKER_DELAY_SECONDS - now)


def hint_cut(bottom: int, limit: int) -> bool:
    """A hint whose lower edge is under the navigation bar."""
    return bottom > limit


def plain(label: str) -> str:
    """A tile's text without the « ● » of a chosen one or the « ✓ » of a placed one."""
    text = spaced(label)
    for marker in MARKERS:
        text = text.removeprefix(marker)
    return text


def choices_shown(
    forms: Sequence[dict[str, Any]], labels: set[str], descriptions: set[str]
) -> list[int]:
    """Indexes of the forms whose prompt, choices, rows and picture are on the screen."""
    shown = []
    for index, form in enumerate(forms):
        picture = form.get("picture")
        if (
            spaced(form["prompt"]) in labels
            and {spaced(choice) for choice in form["choices"]} <= labels
            and all(spaced(row) in labels for row in form.get("visualRows", ()) if "★" not in row)
            and (not picture or spaced(picture["description"]) in descriptions)
        ):
            shown.append(index)
    return shown


def questions_shown(
    game: dict[str, Any], questions: Iterable[int], labels: set[str], descriptions: set[str]
) -> list[tuple[int, int]]:
    """The (question, form index) pairs on the screen, out of the questions it can be."""
    return [
        (question, index)
        for question in questions
        for index in choices_shown(question_forms(game, question), labels, descriptions)
    ]


def told_apart_by_picture(game: dict[str, Any], shown: Sequence[tuple[int, int]]) -> list[str]:
    """The picture of each of these forms, when only their pictures differ; otherwise nothing.

    A reading question may describe every picture as « L’image du mot à trouver », so that the
    description does not give the word away: then no text on the screen tells its forms apart."""
    forms = [question_forms(game, question)[index] for question, index in shown]
    words = {
        (
            spaced(form["prompt"]),
            tuple(sorted(form["choices"])),
            tuple(form.get("visualRows", ())),
            (form.get("picture") or {}).get("description"),
        )
        for form in forms
    }
    pictures = [form["picture"]["art"] for form in forms if form.get("picture")]
    if len(forms) < 2 or len(words) > 1 or len(set(pictures)) < len(forms):
        return []
    return pictures


def silent_texts(game: dict[str, Any], form: dict[str, Any]) -> list[str]:
    """The choices or tiles that are silent on purpose (item A10 of the pre-publication checklist).

    Silence is allowed only together: every choice of the form, or every tile of the matching
    game. One choice or tile without a clip among others that have one is a mistake."""

    def voiced(part: dict[str, Any], roles: Iterable[str]) -> bool:
        presentation = part.get("presentation") or {}
        return any(presentation.get(role, {}).get("clip") for role in roles)

    if game["type"] == "tap-to-choose":
        roles = [f"choice-{number}" for number in range(1, len(form["choices"]) + 1)]
        return [] if voiced(form, roles) else list(form["choices"])
    if game["type"] == "matching":
        sides = ("left", "right")
        if any(voiced(pair, sides) for pairs in board_sets(game) for pair in pairs):
            return []
        return [form[side] for side in sides]
    return []


def sets_shown(game: dict[str, Any], labels: set[str]) -> list[int]:
    """Indexes of the board sets whose words are all on the screen, telling equal boards apart."""
    wanted = ("left", "right") if game["type"] == "matching" else ("text",)
    shown: list[int] = []
    seen: set[tuple[tuple[str, ...], ...]] = set()
    for index, members in enumerate(board_sets(game)):
        if all(spaced(member[side]) in labels for member in members for side in wanted):
            key = tuple(
                tuple(spaced(str(member[side])) for side in (*wanted, "basket") if side in member)
                for member in members
            )
            if key not in seen:
                seen.add(key)
                shown.append(index)
    return shown


def parse_volume(output: str) -> int | None:
    """The media volume from ``cmd media_session volume --get``, or None if it did not say."""
    found = re.search(r"volume is (\d+) in range", output)
    return int(found[1]) if found else None


def lines_after(lines: Sequence[str], last: str | None) -> list[str]:
    """The log lines after ``last``; all of them once the log has rolled past it.

    A position would go stale when the emulator drops old lines, and hide new errors."""
    for index in range(len(lines) - 1, -1, -1):
        if lines[index] == last:
            return list(lines[index + 1 :])
    return list(lines)


def proves_clip(text: str, started_texts: Sequence[str]) -> bool:
    """Whether the clip(s) that started are the recording of exactly this text."""
    return bool(started_texts) and all(spaced(heard) == spaced(text) for heard in started_texts)


@dataclass(frozen=True)
class ClipBook:
    """The approved clips of the app: each key's exact text."""

    texts: dict[str, str]

    @classmethod
    def load(cls, manifest: Path) -> ClipBook:
        clips = json.loads(manifest.read_text(encoding="utf-8"))["clips"]
        return cls({key: spaced(clip["text"]) for key, clip in clips.items()})

    def has(self, text: str) -> bool:
        return spaced(text) in self.texts.values()

    @staticmethod
    def exempt(text: str, exempt_texts: Collection[str]) -> bool:
        """Whether a text may go without a clip: a story line or an app string with no 🔊."""
        return spaced(text) in {spaced(known) for known in exempt_texts}

    def presented(self, *parts: dict[str, Any]) -> set[str]:
        """The texts the definitions give an approved clip, through their ``presentation`` roles.

        The app shows a 🔊 for the clip a definition names, not for any clip that happens to
        say the same words (the choice « 8 » has a number clip of its own)."""
        texts: set[str] = set()
        for part in parts:
            for entry in (part.get("presentation") or {}).values():
                key = entry.get("clip") if isinstance(entry, dict) else None
                if key in self.texts:
                    texts.add(self.texts[key])
        return texts

    def heard(self, keys: Iterable[str]) -> list[str]:
        """The text each started clip key records, a key the manifest lacks shown as itself."""
        return [self.texts.get(key, key) for key in keys]


@dataclass
class RoundResult:
    forms: list[str]
    score: int
    maximum: int


@dataclass
class GameResult:
    game: str
    kind: str = ""
    rounds: list[RoundResult] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)
    clips_proven: int = 0
    exempt_texts: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.problems

    @property
    def forms_seen(self) -> list[str]:
        return sorted({label for played in self.rounds for label in played.forms}, key=_form_order)

    @property
    def best(self) -> RoundResult | None:
        return max(self.rounds, key=lambda played: played.score, default=None)

    def line(self) -> str:
        best = self.best
        score = f"{best.score}/{best.maximum}" if best else "-"
        return (
            f"{'ok  ' if self.ok else 'FAIL'} {self.game}: forms {' '.join(self.forms_seen) or '-'}"
            f" | score {score} | clips proven {self.clips_proven}"
            f" | problems {len(self.problems)}"
        )

    def to_json(self) -> dict[str, Any]:
        best = self.best
        return {
            "kind": self.kind,
            "ok": self.ok,
            "forms_seen": self.forms_seen,
            "score": best.score if best else None,
            "maximum": best.maximum if best else None,
            "rounds": [
                {"forms": played.forms, "score": played.score, "maximum": played.maximum}
                for played in self.rounds
            ],
            "clips_proven": self.clips_proven,
            "texts_without_clip": self.exempt_texts,
            "problems": self.problems,
        }


def _form_order(label: str) -> tuple[int, int]:
    form = parse_form(label)
    return form.question, form.index


@dataclass
class Report:
    games: list[GameResult] = field(default_factory=list)

    @property
    def exit_code(self) -> int:
        return 0 if self.games and all(result.ok for result in self.games) else 1

    def to_json(self) -> dict[str, Any]:
        return {
            "ok": self.exit_code == 0,
            "games": {result.game: result.to_json() for result in self.games},
        }


# ---------------------------------------------------------------------------------------------
# The device: everything below needs adb and an installed app.
# ---------------------------------------------------------------------------------------------

HEAR_SECONDS = 8
SPEAKER_WAIT_SECONDS = 24
# Far more than any catalogue needs: only stops a list that never settles.
MOST_SCROLLS = 60
BOTTOM_BAR = "android:id/navigationBarBackground"
# The read-aloud and app log.
LOG_FILTER = ("-b", "main", "-s", "ReadAloud:I", "AppForKids:W", "AndroidRuntime:E")


class GameAborted(Exception):
    """The game cannot go on from the screen it is on."""


@dataclass(frozen=True)
class Speaker:
    bounds: tuple[int, int, int, int]
    enabled: bool


def bounds_of(node: ET.Element) -> tuple[int, int, int, int]:
    left, top, right, bottom = map(int, re.findall(r"\d+", node.attrib["bounds"]))
    return left, top, right, bottom


def screencap() -> bytes:
    return subprocess.run(
        ["adb", "exec-out", "screencap", "-p"], capture_output=True, check=True, timeout=30
    ).stdout


@dataclass
class Snap:
    """One reading of the screen: every check of that screen is made from this one dump."""

    nodes: list[ET.Element]
    texts: set[str]
    descriptions: set[str]
    limit: int
    at: float

    def bounds_of(self, text: str) -> tuple[int, int, int, int] | None:
        for node in self.nodes:
            if spaced(node.get("text")) == spaced(text):
                return bounds_of(node)
        return None

    def described_bounds(self, description: str) -> tuple[int, int, int, int] | None:
        for node in self.nodes:
            if spaced(node.get("content-desc")) == spaced(description):
                return bounds_of(node)
        return None


class Player:
    """Plays games on the installed app, recording problems rather than raising on them."""

    def __init__(
        self,
        options: Options,
        app: AppProfile,
        package: str,
        driver: InstalledApp | None = None,
    ) -> None:
        self.driver = driver or InstalledApp(app, package)
        self.options = options
        self.app = app
        self.package = package
        self.ui = self.driver.ui
        self.book = ClipBook.load(app.assets / "audio/manifest.json")
        self.focus = Focus(options.questions, options.forms)
        self.result = GameResult("")
        self.game: dict[str, Any] = {}
        self.folder = options.evidence
        self.scope: set[str] = set()
        self.silent: set[str] = set()
        self.last_line: str | None = None
        self.wait_is_set = False
        self.wait_to_restore: bool | None = None
        self.display_height: int | None = None
        self.stream: LogStream | None = None

    # --- bookkeeping -------------------------------------------------------------------------

    def problem(self, message: str) -> None:
        if message not in self.result.problems:
            self.result.problems.append(message)
            print(f"  PROBLEM {self.result.game}: {message}", flush=True)

    def check(self, what: str, action: Callable[[], object]) -> bool:
        """Run a check that must not stop the game: its failure is a problem."""
        try:
            action()
        except AssertionError as error:
            self.problem(f"{what}: {str(error)[:300]}")
            self.shot(f"PROBLEM-{what[:30]}")
            return False
        return True

    def shot(self, name: str) -> None:
        safe = re.sub(r"[^\w.-]+", "_", name)
        folder = self.folder / self.result.game
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"{safe}.png").write_bytes(screencap())

    # --- the screen --------------------------------------------------------------------------

    def look(self, fresh: bool = False) -> Snap:
        """Read the screen: the last dump if nothing was tapped since, else a new one.

        A tile's text is kept as shown and also without its « ● » or « ✓ », so a chosen card or a
        visual row that starts with « ● » is found either way. A save-failure dialog ends the game
        by name instead of leaving a string of follow-on failures."""
        hierarchy = self.driver.read_hierarchy(fresh=fresh)
        for _ in range(3):
            if hierarchy is not None:
                break
            time.sleep(0.5)
            hierarchy = self.driver.read_hierarchy(fresh=True)
        if hierarchy is None:
            raise GameAborted("the screen could not be read")
        limit = next(
            (
                bounds_of(node)[1]
                for node in hierarchy.iter("node")
                if node.get("resource-id") == BOTTOM_BAR
            ),
            None,
        )
        if limit is None:
            if self.display_height is None:
                self.display_height = self.driver.display_size()[1]
            limit = self.display_height
        nodes = [node for node in hierarchy.iter("node") if node.get("package") == self.package]
        snap = Snap(
            nodes,
            {form(node.get("text") or "") for node in nodes for form in (spaced, plain)},
            {spaced(node.get("content-desc")) for node in nodes},
            limit,
            time.monotonic(),
        )
        for name in ("result_save_failed", "progress_save_failed"):
            if spaced(self.ui.text(name)) in snap.texts:
                self.problem(f"the app showed its dialog {self.ui.text(name)!r}")
                self.shot("PROBLEM-save-failure-dialog")
                raise GameAborted(f"the app could not save: {self.ui.text(name)!r}")
        return snap

    def settle(
        self, texts: Iterable[str] = (), descriptions: Iterable[str] = (), seconds: float = 8
    ) -> Snap:
        """The first reading that shows all of these, else the last one (checks then report it)."""
        wanted = {spaced(text) for text in texts}
        described = {spaced(text) for text in descriptions}
        deadline = time.monotonic() + seconds
        if not self.driver.has_cached_screen():
            # Right after a tap the first reading often still shows the old screen.
            time.sleep(0.4)
        snap = self.look()
        while not (wanted <= snap.texts and described <= snap.descriptions):
            if time.monotonic() >= deadline:
                break
            time.sleep(0.2)
            snap = self.look(fresh=True)
        return snap

    def verify(
        self,
        what: str,
        snap: Snap,
        texts: Iterable[str] = (),
        descriptions: Iterable[str] = (),
    ) -> None:
        """Texts and descriptions that the screen reading must show; a text may be scrolled to."""
        for text in texts:
            if spaced(text) not in snap.texts:
                self.check(what, partial(self.driver.visible, text))
        for description in descriptions:
            if spaced(description) not in snap.descriptions:
                self.problem(f"{what}: expected the description {description!r}")
                self.shot(f"PROBLEM-{what[:30]}")

    def scroll(self, down: bool) -> None:
        container = next(
            (node for node in self.look().nodes if node.get("scrollable") == "true"), None
        )
        if container is None:
            return
        left, top, right, bottom = bounds_of(container)
        x, quarter = (left + right) // 2, (bottom - top) // 4
        start, end = (
            (bottom - quarter, top + quarter) if down else (top + quarter, bottom - quarter)
        )
        self.driver.adb("shell", "input", "swipe", str(x), str(start), str(x), str(end), "300")
        time.sleep(0.4)

    def scroll_top(self) -> None:
        for _ in range(3):
            self.scroll(down=False)

    def reach(self, text: str) -> bool:
        """Scroll until the text shows with room below it, going on until the list ends.

        The bound is the end of the list, not a time: a long catalogue on a busy computer takes
        as long as it takes. It looks down from here first, then up to the top."""
        for down in (True, False):
            before: list[tuple[str | None, str | None]] | None = None
            for _ in range(MOST_SCROLLS):
                snap = self.look(fresh=True)
                bounds = snap.bounds_of(text)
                if bounds is not None and bounds[3] < snap.limit:
                    return True
                shown = [(node.get("text"), node.get("bounds")) for node in snap.nodes]
                if shown == before:
                    break
                before = shown
                self.scroll(down)
        return False

    def collect_labels(self) -> tuple[set[str], set[str]]:
        """Every text and description of a screen that scrolls, read top to bottom."""
        self.scroll_top()
        texts: set[str] = set()
        descriptions: set[str] = set()
        quiet = 0
        for _ in range(12):
            snap = self.look(fresh=True)
            new = (snap.texts - texts) or (snap.descriptions - descriptions)
            quiet = 0 if new else quiet + 1
            texts |= snap.texts
            descriptions |= snap.descriptions
            if quiet >= 2:
                break
            self.scroll(down=True)
        self.scroll_top()
        return texts, descriptions

    # --- the read-aloud log ------------------------------------------------------------------

    def log_lines(self) -> list[str]:
        """The read-aloud and app log; reading it leaves the screen reading valid.

        From the running stream while there is one, else from a new ``logcat -d``."""
        lines = None if self.stream is None else self.stream.lines()
        if lines is None:
            log = self.driver.adb(
                "logcat", "-d", *LOG_FILTER, check=False, preserve_hierarchy=True
            ).stdout
            lines = log.splitlines()
        return [line for line in lines if line.strip() and not line.startswith("---")]

    def stop_stream(self) -> None:
        if self.stream is not None:
            self.stream.close()
            self.stream = None

    def reset_log(self) -> None:
        """Forget the clips logged so far, keeping any playback or app error as a problem."""
        lines = self.log_lines()
        for line in lines_after(lines, self.last_line):
            if "ReadAloud" not in line or "Could not" in line or "unavailable" in line:
                self.problem(f"app log: {line.strip()}")
        self.last_line = lines[-1] if lines else None

    def started(self) -> list[str]:
        new = lines_after(self.log_lines(), self.last_line)
        return re.findall(r"Naming ([A-Za-z0-9_-]+)", "\n".join(new))

    def wait_started(self, seconds: float) -> list[str]:
        deadline = time.monotonic() + seconds
        keys = self.started()
        while not keys and time.monotonic() < deadline:
            time.sleep(0.2)
            keys = self.started()
        return keys

    def expect_clip(self, text: str, where: str, seconds: float = HEAR_SECONDS) -> None:
        """The clip that starts must be the recording of this text."""
        if self.options.silent or spaced(text) not in self.scope:
            return
        keys = self.wait_started(seconds)
        if proves_clip(text, self.book.heard(keys)):
            self.result.clips_proven += 1
        else:
            self.problem(f"{where}: expected the clip of {text!r}, started {keys or 'nothing'}")

    def expect_silence(self, where: str, seconds: float = 1.5) -> None:
        """Nothing starts by itself: a clip that starts here is a problem."""
        if self.options.silent:
            return
        time.sleep(seconds)
        if keys := self.started():
            self.problem(f"{where}: {keys} started by itself")

    # --- the 🔊 ------------------------------------------------------------------------------

    def exempt_texts(self) -> list[str]:
        """Story lines (recordings are optional) and the app's own strings, shown without a 🔊."""
        story = self.game.get("story") or {}
        return [*story.values(), *self.ui.strings.values()]

    def base_scope(self) -> set[str]:
        """Texts with a 🔊 on any screen of the game: its titled clips, the app's own strings."""
        game, book = self.game, self.book
        keys = (
            f"game-{game['id']}-{name}"
            for name in ("title", "instructions", "worked-example", "story-intro", "story-ending")
        )
        ui = {spaced(text) for text in self.ui.strings.values()}
        app_clips = {text for key, text in book.texts.items() if not key.startswith("game-")}
        return (
            {book.texts[key] for key in keys if key in book.texts}
            | book.presented(game)
            | (ui & app_clips)
        )

    def use(self, *parts: dict[str, Any]) -> None:
        """The texts that should show a 🔊 now: the game's, plus those of the form on screen."""
        self.scope = {spaced(text) for text in self.base_scope() | self.book.presented(*parts)}
        forms = [part for part in parts if "choices" in part or "left" in part]
        self.silent = {text for form in forms for text in silent_texts(self.game, form)}
        # A title may stay without a recording (docs/read-aloud.md); it is listed in the result.
        if f"game-{self.game['id']}-title" not in self.book.texts:
            self.silent.add(self.game["title"])

    def speakers_in(self, snap: Snap) -> dict[str, Speaker]:
        found: dict[str, Speaker] = {}
        for node in snap.nodes:
            name = spaced(node.get("content-desc"))
            if name.startswith(spaced(self.ui.text("listen_to", ""))):
                found.setdefault(name, Speaker(bounds_of(node), node.get("enabled") == "true"))
        return found

    def tap_and_hear(
        self,
        texts: Iterable[str],
        where: str,
        snap: Snap,
        shown_at: float | None = None,
        *,
        feedback: bool = False,
    ) -> None:
        """Tap the 🔊 of each text on this screen and prove the clip that starts is its own.

        The one reading of the screen gives every 🔊's place, since a tap on a 🔊 moves nothing. A
        text without an approved clip is a problem unless exempt or silent on purpose; a silent
        text must show no 🔊. ``shown_at`` is when the first
        text appeared, for the 15 second wait of P3 and later screens. The 🔊 of a ``feedback``
        message never waits.
        """
        if self.options.silent:
            return
        delayed = not feedback and self.options.speaker_wait and delayed_speakers(self.game["year"])
        for text in texts:
            if spaced(text) not in self.scope:
                silent = text in self.silent
                if silent and spaced(self.ui.text("listen_to", text)) in self.speakers_in(snap):
                    self.problem(f"{where}: a 🔊 for the silent text {text!r}")
                if silent or self.book.exempt(text, self.exempt_texts()):
                    if text not in self.result.exempt_texts:
                        self.result.exempt_texts.append(text)
                else:
                    self.problem(f"{where}: no approved clip for {text!r}")
                continue
            found, snap = self.wait_for_speaker(
                text, where, snap, shown_at, delayed, at_once=feedback
            )
            shown_at = None
            if found is None:
                continue
            self.reset_log()
            left, top, right, bottom = found.bounds
            self.driver.adb(
                "shell",
                "input",
                "tap",
                str((left + right) // 2),
                str((top + bottom) // 2),
                preserve_hierarchy=True,
            )
            self.expect_clip(text, f"{where}: 🔊 of {text!r}")

    def wait_for_speaker(
        self,
        text: str,
        where: str,
        snap: Snap,
        shown_at: float | None,
        delayed: bool,
        *,
        at_once: bool = False,
    ) -> tuple[Speaker | None, Snap]:
        name = spaced(self.ui.text("listen_to", text))
        deadline = time.monotonic() + SPEAKER_WAIT_SECONDS
        first = True
        absent = 0
        while True:
            found = self.speakers_in(snap).get(name)
            if found is not None:
                if first and shown_at is not None:
                    complaint = delay_problem(delayed, found.enabled, snap.at - shown_at)
                    if complaint:
                        self.problem(f"{where}: {text!r}: {complaint}")
                if first and at_once and not found.enabled:
                    self.problem(f"{where}: the feedback 🔊 of {text!r} waited")
                first = False
                if found.enabled:
                    return found, snap
                if delayed:
                    # Sleep the known part of the wait instead of reading the screen through it.
                    time.sleep(unlock_wait(self.driver.tapped_at, time.monotonic()))
            else:
                absent += 1
                if absent == 2:
                    # Scroll to the text; its 🔊 shows beside it.
                    self.check(f"{where}: reveal {text!r}", partial(self.driver.visible, text))
                elif absent >= 4:
                    self.problem(f"{where}: no 🔊 for {text!r}, which has an approved clip")
                    return None, snap
            if time.monotonic() >= deadline:
                state = "was not found" if found is None else "stayed disabled"
                self.problem(f"{where}: the 🔊 of {text!r} {state}")
                return None, snap
            time.sleep(0.5)
            snap = self.look(fresh=True)

    # --- steps shared by every kind of game --------------------------------------------------

    def check_feedback(self, text: str, where: str, snap: Snap) -> None:
        """The message after a choice is read by itself in every year; its 🔊 reads it again."""
        if self.options.silent:
            return
        if spaced(text) in self.scope:
            self.expect_clip(text, f"{where} read by itself")
        elif not self.book.has(text):
            self.expect_silence(where)
        self.tap_and_hear([text], where, snap, feedback=True)

    def check_hint(self, snap: Snap, hint: str, where: str) -> None:
        """The hint is whole above the navigation bar, and read by itself."""
        bounds = snap.bounds_of(hint)
        if bounds is None:
            self.check(f"{where}: hint", partial(self.driver.visible, hint))
            snap = self.look(fresh=True)
            bounds = snap.bounds_of(hint)
        if bounds is not None and hint_cut(bounds[3], snap.limit):
            self.problem(
                f"{where}: the hint ends at {bounds[3]} px, under the bar at {snap.limit} px"
            )
        self.check_feedback(hint, f"{where} hint", snap)

    def set_speaker_wait(self, on: bool) -> None:
        """Turn the parents' 15 second wait on or off from the chooser, noting how it was."""
        driver, wanted = self.driver, str(on).lower()
        setting = self.ui.text("speaker_wait")
        driver.tap(self.ui.text("parents_area"))
        driver.pass_parent_check()
        if driver.visible(setting).get("checked") != wanted:
            self.wait_to_restore = not on
            driver.tap(setting)
            if driver.visible(setting).get("checked") != wanted:
                raise GameAborted(f"the parents' area did not turn {setting!r} to {wanted}")
        driver.tap(self.ui.text("back"))
        self.wait_is_set = True

    def restore_speaker_wait(self) -> None:
        """Leave the parents' wait as this run found it."""
        if self.wait_to_restore is not None:
            self.driver.restart_app()
            self.set_speaker_wait(self.wait_to_restore)

    def reach_game_card(self) -> bool:
        """Scroll to this game's card in the catalogue, opening its series folder if shown."""
        title = self.game["title"]
        series = series_title(self.app, self.game["id"])
        if series:
            snap = self.look(fresh=True)
            if snap.bounds_of(title) is None and self.reach(series):
                self.driver.tap(series)
        return self.reach(title)

    def open_game(self) -> float:
        """Restart the app, choose the test child, find the game and open its instructions.

        Returns when the instructions appeared, for the 15 second wait of P3 and later years.
        """
        game, driver = self.game, self.driver
        driver.restart_app()
        if CHILD not in driver.screen_labels():
            smoke_test.add_child(CHILD, driver)
        if not (self.options.silent or self.wait_is_set) and delayed_speakers(game["year"]):
            self.set_speaker_wait(self.options.speaker_wait)
        driver.tap(CHILD)
        if game.get("classification"):
            smoke_test.show_only(game, driver)
        else:
            driver.choose_filter(
                self.ui.text("year_filter", self.ui.text("all_years_short")), game["year"]
            )
        if not self.reach_game_card():
            raise GameAborted(f"the catalogue does not show {game['title']!r}")
        self.shot("catalogue")
        if not self.options.silent and not self.focus.subset:
            self.use()
            self.tap_and_hear([game["title"]], "catalogue", self.look())
        self.reset_log()
        shown_at = time.monotonic()
        driver.tap(game["title"])
        return shown_at

    def instructions(self, shown_at: float) -> None:
        game = self.game
        self.use()
        story = game.get("story")
        texts = [story["intro"]] if story else []
        texts += [game["instructions"], game["workedExample"]]
        snap = self.settle(texts)
        self.verify("instructions screen", snap, texts)
        self.shot("instructions")
        if not self.options.silent:
            if delayed_speakers(game["year"]):
                self.expect_silence("instructions screen", seconds=1.5)
            else:
                self.expect_clip(game["instructions"], "instructions read on opening")
        if not self.focus.subset:
            self.tap_and_hear([*texts, self.ui.text("play")], "instructions screen", snap, shown_at)
        self.driver.tap(self.ui.text("play"))

    def end_of_round(self, score: int, maximum: int, number: int) -> None:
        game, ui = self.game, self.ui
        self.use()
        story = game.get("story")
        message = completion_message(game, ui)
        shown = [ui.text("game_over"), message, ui.text("round_score", score, maximum)]
        if story:
            shown.append(story["ending"])
        snap = self.settle(shown, seconds=20)
        self.verify("end of game", snap, shown)
        self.shot(f"round{number}-end")
        if not self.focus.subset:
            self.tap_and_hear(
                [ui.text("game_over"), message, *([story["ending"]] if story else [])],
                "end of game",
                snap,
                snap.at,
            )

    # --- one round of each kind --------------------------------------------------------------

    def by_picture(self, shown: list[tuple[int, int]], snap: Snap) -> list[tuple[int, int]]:
        """The one form whose picture is on the screen, when only the pictures tell them apart."""
        pictures = told_apart_by_picture(self.game, shown)
        if not pictures:
            return shown
        question, index = shown[0]
        description = question_forms(self.game, question)[index]["picture"]["description"]
        bounds = snap.described_bounds(description)
        if bounds is None or bounds[0] >= bounds[2] or bounds[1] >= bounds[3]:
            return shown  # Not drawn yet: the caller reads the screen again.
        with tempfile.TemporaryDirectory() as folder:
            screenshot = Path(folder) / "screen.png"
            screenshot.write_bytes(screencap())
            arguments = [
                *("uv", "run", "--locked", "--project", str(ROOT), "python", str(PICTURE_MATCH)),
                *(str(screenshot), ",".join(map(str, bounds))),
                *(str(ART / f"{picture}.webp") for picture in pictures),
            ]
            try:
                done = subprocess.run(arguments, capture_output=True, text=True, timeout=120)
            except subprocess.TimeoutExpired as error:
                raise GameAborted("the pictures could not be compared in 2 minutes") from error
        if done.returncode:
            raise GameAborted(f"the pictures could not be compared: {done.stderr[-300:]}")
        found = done.stdout.strip()
        return shown if found == "none" else [shown[int(found)]]

    def shown_form(
        self, position: int, questions: Sequence[int], snap: Snap
    ) -> tuple[FormId, Snap]:
        """Which form of these questions is on the screen, scrolling to see all of it if needed."""
        deadline = time.monotonic() + 25
        attempt = 0
        shown = self.by_picture(
            questions_shown(self.game, questions, snap.texts, snap.descriptions), snap
        )
        while len(shown) != 1 and time.monotonic() < deadline:
            attempt += 1
            if attempt % 4 == 0:
                texts, descriptions = self.collect_labels()
                snap = self.look(fresh=True)
            else:
                time.sleep(0.3)
                snap = self.look(fresh=True)
                texts, descriptions = snap.texts, snap.descriptions
            shown = self.by_picture(
                questions_shown(self.game, questions, texts, descriptions), snap
            )
        if len(shown) != 1:
            self.shot(f"PROBLEM-question-{position}")
            raise GameAborted(f"question {position}: {len(shown)} forms match the screen")
        return FormId(*shown[0]), snap

    def play_choices(self, number: int) -> RoundResult:
        game, ui, smoke = self.game, self.ui, self.driver
        count = len(game["questions"])
        maximum, score = maximum_score(count), 0
        seen: list[str] = []
        left = list(range(1, count + 1))
        for position in range(1, count + 1):
            snap = self.settle([ui.text("question_progress", position, count)], seconds=20)
            self.verify("progress", snap, [ui.text("question_progress", position, count)])
            # A shuffled game asks its questions in any order, each once a round.
            possible = left if game.get("questionOrder") == "shuffled" else left[:1]
            shown, snap = self.shown_form(position, possible, snap)
            question, index, label = shown.question, shown.index, shown.label
            left.remove(question)
            form = question_forms(game, question)[index]
            seen.append(label)
            thorough = self.focus.thorough(question, index)
            self.use(form)
            name = f"round{number}-q{question:02}{label[len(str(question)) :]}"
            self.verify(
                f"{label}: points at the start",
                snap,
                descriptions=[ui.quantity("question_points", 2, 2, score, maximum)],
            )
            if thorough:
                self.shot(f"{name}-1ask")
                self.tap_and_hear([form["prompt"], *form["choices"]], f"{label} question", snap)
                wrongs = [choice for choice in form["choices"] if choice != form["answer"]]
                self.reset_log()
                smoke.tap(wrongs[question % len(wrongs)])
                points = ui.quantity("question_points", 1, 1, score, maximum)
                snap = self.settle([form["retryFeedback"]], [points])
                self.verify(f"{label}: retry hint", snap, [form["retryFeedback"]], [points])
                self.check_hint(snap, form["retryFeedback"], label)
                self.shot(f"{name}-2wrong")
            won = slot_points(1 if thorough else 0)
            self.reset_log()
            smoke.tap(form["answer"])
            score += won
            points = ui.quantity("points_won", won, won, score, maximum)
            snap = self.settle([form["correctFeedback"]], [points])
            self.verify(f"{label}: correct answer", snap, [form["correctFeedback"]], [points])
            if thorough:
                self.shot(f"{name}-3right")
                self.check_feedback(form["correctFeedback"], f"{label} correct feedback", snap)
            smoke.tap(ui.text("next" if position < count else "finish"))
        return RoundResult(seen, score, maximum)

    def shown_set(self) -> int:
        """Which set of pairs or cards the board shows: from one reading, else the whole screen."""
        snap = self.look()
        shown = sets_shown(self.game, snap.texts)
        deadline = time.monotonic() + 25
        while len(shown) != 1 and time.monotonic() < deadline:
            texts, _ = self.collect_labels()
            shown = sets_shown(self.game, texts)
        if len(shown) != 1:
            self.shot("PROBLEM-set")
            raise GameAborted(f"{len(shown)} sets of the board match the screen")
        return shown[0]

    def play_pairs(self, number: int) -> RoundResult:
        game, ui, smoke = self.game, self.ui, self.driver
        self.settle([ui.text("pair_progress", 0, len(board_sets(game)[0]))], seconds=20)
        index = self.shown_set()
        pairs = board_sets(game)[index]
        count, maximum, score = len(pairs), maximum_score(len(pairs)), 0
        thorough = self.focus.thorough(0, index)
        label = FormId(0, index).label
        snap = self.look()
        self.verify(
            "start of the board",
            snap,
            [ui.text("pair_progress", 0, count)],
            [ui.text("score_so_far", 0, maximum)],
        )
        self.shot(f"round{number}-board")
        for position, pair in enumerate(pairs, start=1):
            tries = pair_wrong_tries(position, count, thorough)
            where = f"set {label} pair {position}"
            self.use(pair)
            if thorough:
                self.tap_and_hear([pair["left"], pair["right"]], where, self.look())
            smoke.tap(pair["left"])
            chosen = ui.text("chosen_word", pair["left"])
            snap = self.settle([chosen])
            if spaced(chosen) not in snap.texts:
                # The line sits above the board: the last pairs scroll it off the screen.
                self.scroll_top()
                snap = self.look(fresh=True)
            self.verify(where, snap, [chosen])
            if tries:
                self.reset_log()
                smoke.tap(pairs[position]["right"])
                points = ui.quantity("pair_points", 1, 1, score, maximum)
                progress = ui.text("pair_progress", position - 1, count)
                snap = self.settle([pair["retryFeedback"], progress], [points])
                self.verify(
                    f"{where}: retry hint", snap, [pair["retryFeedback"], progress], [points]
                )
                self.check_hint(snap, pair["retryFeedback"], where)
                self.shot(f"round{number}-pair{position:02}-2wrong")
            self.reset_log()
            smoke.tap(pair["right"])
            won = slot_points(tries)
            score += won
            points = ui.quantity("points_won", won, won, score, maximum)
            progress = ui.text("pair_progress", position, count)
            snap = self.settle([pair["correctFeedback"], progress], [points])
            self.verify(
                f"{where}: correct answer", snap, [pair["correctFeedback"], progress], [points]
            )
            if thorough:
                self.shot(f"round{number}-pair{position:02}-3right")
                self.check_feedback(pair["correctFeedback"], f"{where} correct feedback", snap)
        smoke.tap(ui.text("finish"))
        return RoundResult([label], score, maximum)

    def play_sorting(self, number: int) -> RoundResult:
        game, ui, smoke = self.game, self.ui, self.driver
        self.settle([ui.text("sort_progress", 0, len(board_sets(game)[0]))], seconds=20)
        index = self.shown_set()
        items = board_sets(game)[index]
        count, maximum, score = len(items), maximum_score(len(items)), 0
        thorough = self.focus.thorough(0, index)
        label = FormId(0, index).label
        baskets = [basket["label"] for basket in game["baskets"]]
        snap = self.look()
        self.verify("start of the board", snap, [ui.text("sort_progress", 0, count)])
        self.shot(f"round{number}-board")
        if thorough:
            self.use(*game["baskets"])
            self.tap_and_hear(baskets, f"set {label} baskets", snap)
        for position, item in enumerate(items, start=1):
            where = f"set {label} card {position}"
            tries = 1 if thorough else 0
            self.use(item)
            if thorough:
                self.tap_and_hear([item["text"]], where, self.look())
            smoke.tap(item["text"])
            chosen = ui.text("chosen_item", item["text"])
            self.verify(where, self.settle([chosen]), [chosen])
            if tries:
                wrong = next(basket for basket in baskets if basket != item["basket"])
                self.reset_log()
                smoke.tap(wrong)
                points = ui.quantity("item_points", 1, 1, score, maximum)
                snap = self.settle([item["retryFeedback"]], [points])
                self.verify(f"{where}: retry hint", snap, [item["retryFeedback"]], [points])
                self.check_hint(snap, item["retryFeedback"], where)
                self.shot(f"round{number}-card{position:02}-2wrong")
            self.reset_log()
            smoke.tap(item["basket"])
            won = slot_points(tries)
            score += won
            points = ui.quantity("points_won", won, won, score, maximum)
            progress = ui.text("sort_progress", position, count)
            snap = self.settle([item["correctFeedback"], progress], [points])
            self.verify(
                f"{where}: correct answer", snap, [item["correctFeedback"], progress], [points]
            )
            if thorough:
                self.shot(f"round{number}-card{position:02}-3right")
                self.check_feedback(item["correctFeedback"], f"{where} correct feedback", snap)
        smoke.tap(ui.text("finish"))
        return RoundResult([label], score, maximum)

    def play_round(self, number: int) -> RoundResult:
        kind = self.game["type"]
        if kind == "tap-to-choose":
            return self.play_choices(number)
        if kind == "matching":
            return self.play_pairs(number)
        return self.play_sorting(number)

    # --- the whole game ----------------------------------------------------------------------

    def starts_at_zero(self) -> None:
        """After « Rejouer »: the first question or an empty board, with no points yet."""
        game, ui = self.game, self.ui
        if game["type"] == "tap-to-choose":
            count = len(game["questions"])
            texts = [ui.text("question_progress", 1, count)]
            descriptions = [ui.quantity("question_points", 2, 2, 0, maximum_score(count))]
        elif game["type"] == "matching":
            count = len(board_sets(game)[0])
            texts = [ui.text("pair_progress", 0, count)]
            descriptions = [ui.text("score_so_far", 0, maximum_score(count))]
        else:
            texts, descriptions = [ui.text("sort_progress", 0, len(board_sets(game)[0]))], []
        snap = self.settle(texts, descriptions, seconds=20)
        self.verify("replay starts at zero", snap, texts, descriptions)

    def card_texts(self) -> list[str]:
        """The texts of this game's own card in the catalogue, found from its title.

        The title is first scrolled into the upper half, so the whole card shows. The card is the
        smallest container of the title that also holds the year tag; a container with several
        year tags is the list, not a card, and then the card cannot be told apart."""
        title = spaced(self.game["title"])
        height = self.display_height or self.driver.display_size()[1]
        for attempt in range(6):
            hierarchy = self.driver.read_hierarchy(fresh=True)
            if hierarchy is None:
                continue
            parents = {child: parent for parent in hierarchy.iter() for child in parent}
            node = next(
                (
                    n
                    for n in hierarchy.iter("node")
                    if n.get("package") == self.package and spaced(n.get("text")) == title
                ),
                None,
            )
            if node is None:
                continue
            top = bounds_of(node)[1]
            if attempt < 5 and top > height * 0.45:
                self.scroll(down=True)
                continue
            if attempt < 5 and top < height * 0.1:
                self.scroll(down=False)
                continue
            holder: ET.Element | None = node
            while holder is not None:
                nodes = [n for n in holder.iter("node") if n.get("package") == self.package]
                texts = [spaced(n.get("text")) for n in nodes]
                if (tags := texts.count(self.game["year"])) >= 1:
                    if tags == 1:
                        return texts
                    break
                holder = parents.get(holder)
            (self.folder / self.result.game).mkdir(parents=True, exist_ok=True)
            (self.folder / self.result.game / "catalogue.xml").write_text(
                ET.tostring(hierarchy, encoding="unicode"), encoding="utf-8"
            )
            return []
        return []

    def best_on_card(self, best: RoundResult) -> None:
        ui = self.ui
        texts = self.card_texts() if self.reach_game_card() else []
        if not texts:
            self.problem("best score on the card: the game's card was not found")
            return
        if spaced(ui.text("game_done")) not in texts:
            self.problem(f"game card: no {ui.text('game_done')!r} on it, it shows {texts}")
        shown = re.compile(spaced(ui.pattern("best_score", r"(\d+)", r"(\d+)").pattern))
        cards = [found for text in texts if (found := shown.fullmatch(text))]
        if any(int(card[1]) >= best.score and int(card[2]) == best.maximum for card in cards):
            return
        seen = [card[0] for card in cards] or "no best score"
        self.problem(
            f"best score on the card: expected {ui.text('best_score', best.score, best.maximum)!r}, "
            f"saw {seen}"
        )
        self.shot("PROBLEM-best-score")

    def play_game(self, reference: str) -> GameResult:
        self.result = GameResult(reference)
        result = self.result
        try:
            path = resolve_game_path(reference, self.app.assets / "games")
            self.game = json.loads(path.read_text(encoding="utf-8"))
            result.game = str(self.game.get("id", reference))
            result.kind = str(self.game.get("type", ""))
        except (OSError, ValueError) as error:
            self.problem(f"cannot read the definition: {error}")
            return result
        if wrong := validate_requests(self.game, self.focus):
            for message in wrong:
                self.problem(message)
            return result
        self.driver.adb("logcat", "-c", check=False)
        self.last_line = None
        if not self.options.plain_adb:
            self.stream = LogStream(("adb", "logcat", *LOG_FILTER))
        tracker = FormTracker(self.focus.forms)
        try:
            self.play_rounds(tracker)
        except (AssertionError, GameAborted) as error:
            self.problem(f"stopped: {str(error)[:300]}")
            self.shot("PROBLEM-stopped")
        finally:
            # The last look for errors reads the whole log at once: no line can still be on its way.
            self.stop_stream()
            self.reset_log()
        for form in tracker.missing():
            self.problem(f"form {form.label} was never shown in {len(result.rounds)} rounds")
        crash = self.driver.adb("logcat", "-d", "-b", "crash", check=False).stdout
        if any(self.package in line for line in crash.splitlines()):
            self.problem("the app crashed (see the crash log)")
        return result

    def play_rounds(self, tracker: FormTracker) -> None:
        result = self.result
        shown_at = self.open_game()
        self.instructions(shown_at)
        limit = max_rounds(self.options)
        while True:
            round_result = self.play_round(len(result.rounds) + 1)
            result.rounds.append(round_result)
            tracker.record(parse_form(label) for label in round_result.forms)
            self.end_of_round(round_result.score, round_result.maximum, len(result.rounds))
            self.driver.tap(self.ui.text("replay"))
            # « Rejouer » starts at zero: the first question, or an empty board, with no points.
            self.starts_at_zero()
            if not tracker.another_round(len(result.rounds), limit):
                break
        self.driver.tap(self.ui.text("back_to_catalogue"))
        best = result.best
        if best is not None:
            self.best_on_card(best)


def prerequisites(driver: InstalledApp) -> None:
    """Refuse to run unless the phone is offline and muted; never change either."""
    driver.airplane_mode_is_on()
    volume = parse_volume(
        driver.adb("shell", "cmd", "media_session", "volume", "--stream", "3", "--get").stdout
    )
    if volume != 0:
        raise AssertionError(f"Media volume must be 0, it is {volume}; mute it before playing")
    if "package:" not in driver.adb("shell", "pm", "path", driver.package, check=False).stdout:
        raise AssertionError(f"{driver.package} is not installed")


class Timings:
    """Counts and times the adb calls and the waits of a run, to find where the time goes."""

    def __init__(self) -> None:
        self.spent: dict[str, list[float]] = {}

    def install(self) -> None:
        real_run, real_sleep = subprocess.run, time.sleep

        def run(command: Any, *args: Any, **kwargs: Any) -> Any:
            text = " ".join(map(str, command)) if isinstance(command, list) else str(command)
            kind = next(
                (
                    name
                    for name in ("uiautomator", "logcat", "screencap", "input", "dumpsys", "wm")
                    if name in text
                ),
                "other adb" if "adb" in text else "other",
            )
            if kind == "uiautomator":
                frame: Any = sys._getframe(1)
                while frame is not None and frame.f_code.co_filename != __file__:
                    frame = frame.f_back
                kind += "@" + (frame.f_code.co_name if frame is not None else "?")
            started = time.monotonic()
            try:
                return real_run(command, *args, **kwargs)
            finally:
                self.note(kind, time.monotonic() - started)

        def sleep(seconds: float) -> None:
            self.note("sleep", seconds)
            real_sleep(seconds)

        subprocess.run = run  # type: ignore[assignment]
        time.sleep = sleep  # type: ignore[assignment]

    def note(self, kind: str, seconds: float) -> None:
        entry = self.spent.setdefault(kind, [0, 0.0])
        entry[0] += 1
        entry[1] += seconds

    def to_json(self) -> dict[str, Any]:
        return {k: {"count": int(v[0]), "seconds": round(v[1], 1)} for k, v in self.spent.items()}


def write_report(report: Report, folder: Path) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "result.json").write_text(
        json.dumps(report.to_json(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def main(argv: Sequence[str] | None = None) -> int:
    options = parse_args(argv)
    try:
        app = registry().app(options.app)
    except ValueError as error:
        raise SystemExit(str(error)) from error
    package = package_for(app, options.build, options.package)
    options.evidence.mkdir(parents=True, exist_ok=True)
    driver = InstalledApp(app, package)
    try:
        prerequisites(driver)
    except AssertionError as error:
        print(f"Not playing: {error}", file=sys.stderr)
        return 2
    timings = Timings()
    if options.timings:
        timings.install()
    player = Player(options, app, package, driver=driver)
    report = Report()
    started = time.monotonic()
    restore_failed = False
    with nullcontext() if options.plain_adb else driver.persistent_reader():
        try:
            for reference in options.games:
                try:
                    result = player.play_game(reference)
                except Exception as error:  # a game that fails must not stop the next one
                    result = player.result
                    result.problems.append(f"unexpected {type(error).__name__}: {error}")
                report.games.append(result)
                print(result.line(), flush=True)
                write_report(report, options.evidence)
        finally:
            try:
                player.restore_speaker_wait()
            except (AssertionError, GameAborted) as error:
                print(
                    f"The 🔊 wait in the parents' area was not restored: {error}", file=sys.stderr
                )
                restore_failed = True
    if restore_failed:
        return 1
    if options.timings:
        questions = sum(len(played.forms) for game in report.games for played in game.rounds)
        summary = {"seconds": round(time.monotonic() - started), "slots": questions}
        summary.update(timings.to_json())
        print("timings:", json.dumps(summary), flush=True)
    return report.exit_code


if __name__ == "__main__":
    sys.exit(main())
