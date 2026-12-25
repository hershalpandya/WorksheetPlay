#!/usr/bin/env python3
"""Keep the recordings of draft games in step with their texts, for a create-game run.

`bind` gives every displayed text of a game its clip key and lists the ones still to record.
`doubts` compares both hearings of a review folder with the texts, so that a reviewer reads only
the clips that need judgment. `pick` gathers the best take of each clip from several folders.
"""

import argparse
import hashlib
import json
import re
import shutil
import sys
from collections.abc import Collection, Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path
from string import ascii_lowercase
from typing import Any

import languages
from app_registry import default_app_id
from audio_clip import mp3_seconds, too_long
from jsonio import DataError, read_json
from language_packs import SpeechLanguage
from read_aloud import (
    audio_dir,
    evaluate_language_check,
    heard_from_record,
    read_texts,
    save_review,
)

FEEDBACK = ("correctFeedback", "retryFeedback")
HEARINGS = ("transcripts.json", "language-check.json")


def _names_worked_example(game: dict[str, Any]) -> bool:
    """Whether the definition names its own clip for the worked example, as older games do."""
    by_name = f"game-{game['id']}-worked-example"
    entry = (game.get("presentation") or {}).get("workedExample") or {}
    return bool(entry.get("clip", by_name) != by_name)


def fixed_texts(game: dict[str, Any]) -> dict[str, str]:
    """The texts whose clips the app finds by name, without an entry in the definition."""
    story = game.get("story") or {}
    named = _names_worked_example(game)
    texts = {
        "title": game["title"],
        "instructions": game["instructions"],
        "worked-example": None if named else game["workedExample"],
        "story-intro": story.get("intro"),
        "story-ending": story.get("ending"),
    }
    return {f"game-{game['id']}-{name}": text for name, text in texts.items() if text}


def spoken_parts(
    game: dict[str, Any], silent: Collection[str]
) -> Iterator[tuple[dict[str, Any], dict[str, str]]]:
    """Each part of a definition that carries a `presentation`, with the text of each role.

    `silent` names the forms whose choices stay without a recording, such as « 3b », or « tiles »
    for the tiles of a matching game (item A10 of the pre-publication checklist).
    """
    unknown = set(silent)
    named = ("workedExample",) if _names_worked_example(game) else ()
    if roles := {role: game[role] for role in (*named, "completionMessage") if game.get(role)}:
        yield game, roles
    for number, question in enumerate(game.get("questions", ()), 1):
        for letter, form in zip(
            ascii_lowercase, [question, *question.get("variations", ())], strict=False
        ):
            roles = {role: form[role] for role in ("prompt", *FEEDBACK)}
            if f"{number}{letter}" in silent:
                unknown.discard(f"{number}{letter}")
            else:
                roles |= {f"choice-{n}": text for n, text in enumerate(form["choices"], 1)}
            yield form, roles
    if "pairs" in game:
        unknown.discard("tiles")
        sides = () if "tiles" in silent else ("left", "right")
        for pairs in (game["pairs"], *game.get("pairVariations", ())):
            for pair in pairs:
                yield pair, {role: pair[role] for role in (*sides, *FEEDBACK)}
    for basket in game.get("baskets", ()):
        yield basket, {"label": basket["label"]}
    if "items" in game:
        for items in (game["items"], *game.get("itemVariations", ())):
            for item in items:
                yield item, {role: item[role] for role in ("text", *FEEDBACK)}
    if unknown:
        raise DataError(f"{game['id']}: no form {', '.join(sorted(unknown))} to keep silent")


def bind(
    game: dict[str, Any], approved: dict[str, str], silent: Collection[str] = ()
) -> dict[str, str]:
    """Bind every displayed text of `game` to a clip key, in place; returns key to text.

    A text the game already has an approved clip for keeps that clip. Symbols stay.
    """
    prefix = f"game-{game['id']}-"
    texts = fixed_texts(game)
    own = {
        text: key
        for key, text in sorted(approved.items(), reverse=True)
        if key.startswith(prefix) and key not in texts
    }
    for part, roles in spoken_parts(game, silent):
        entries = {
            role: {name: value for name, value in entry.items() if name != "clip"}
            for role, entry in (part.get("presentation") or {}).items()
        }
        for role, text in roles.items():
            digest = hashlib.sha256(text.encode()).hexdigest()[:10]
            bound = ((part.get("presentation") or {}).get(role) or {}).get("clip", "")
            key = bound if approved.get(bound) == text else own.get(text, f"{prefix}clip-{digest}")
            texts[key] = text
            entries.setdefault(role, {})["clip"] = key
        part["presentation"] = {role: entry for role, entry in entries.items() if entry}
        if not part["presentation"]:
            del part["presentation"]
    return texts


def _letters(text: str) -> list[str]:
    return re.findall(r"\w+", text.lower())


@dataclass(frozen=True)
class Take:
    """One recording of a clip, with what the two hearings made of it."""

    folder: Path
    key: str
    entry: dict[str, Any]
    records: tuple[dict[str, Any] | None, dict[str, Any] | None]
    language: SpeechLanguage

    @property
    def text(self) -> str:
        return str(self.entry["text"])

    @property
    def heard(self) -> tuple[str, str]:
        hinted, unhinted = self.records
        return (hinted or {}).get("text", ""), (unhinted or {}).get("transcript", "")

    def finding(self) -> str | None:
        """Why the clip cannot be bundled as it is, if anything."""
        clip = self.folder / f"{self.key}.mp3"
        if too_long(self.text, mp3_seconds(clip.read_bytes(), clip)):
            return "too long for its text"
        if self.records[0] is None:
            return "not transcribed"
        if self.records[1] is None:
            return "not language-checked"
        return evaluate_language_check(self.text, heard_from_record(self.records[1]), self.language)

    def matches(self, *, exact: bool) -> int:
        """How many of the two hearings say the text: by sound, or by every letter."""

        def same(heard: str) -> bool:
            if exact:
                return _letters(heard) == _letters(self.text)
            return (
                self.language.comparable(heard) == self.language.comparable(self.text)
                or self.language.homophone_match(self.text, heard) is not None
            )

        return sum(same(heard) for heard in self.heard)


def takes(folder: Path, language: SpeechLanguage) -> dict[str, Take]:
    """A review folder's clips with the hearings of exactly those recordings."""
    review = read_json(folder / "review.json")
    hearings: list[dict[str, Any]] = [
        read_json(folder / name) if (folder / name).exists() else {} for name in HEARINGS
    ]
    found = {}
    for key, entry in review.items():
        digest = hashlib.sha256((folder / f"{key}.mp3").read_bytes()).hexdigest()
        hinted, unhinted = (
            record if (record := hearing.get(key)) and record.get("sha256") == digest else None
            for hearing in hearings
        )
        found[key] = Take(folder, key, entry, (hinted, unhinted), language)
    return found


def doubtful(clips: Iterable[Take], *, exact: bool) -> list[Take]:
    """The clips a reviewer must judge, the worst first: a finding, or a hearing that differs."""
    ranked = [(take.finding() is None, take.matches(exact=exact), take) for take in clips]
    return [
        take
        for clean, matches, take in sorted(ranked, key=lambda row: row[:2])
        if not clean or matches < 2
    ]


def print_doubts(clips: Collection[Take], *, exact: bool) -> list[Take]:
    found = doubtful(clips, exact=exact)
    for take in found:
        hinted, unhinted = take.heard
        spoken = (take.records[1] or {}).get("language", "?")
        print(
            f"{take.matches(exact=exact)}/2 {take.key} | {take.text} | {hinted or '-'} | "
            f"{spoken}: {unhinted or '-'} | {take.finding() or ''}"
        )
    print(f"{len(found)} of {len(clips)} clips need judgment")
    return found


def pick(
    texts: dict[str, str], folders: Iterable[Path], output: Path, language: SpeechLanguage
) -> dict[str, Take]:
    """Copy the best take of every text, with its hearings, into a new review folder."""
    if output.exists():
        raise DataError(f"{output}: choose a new folder")
    sources = [takes(folder, language) for folder in folders]
    chosen: dict[str, Take] = {}
    for key, text in texts.items():
        candidates = [clips[key] for clips in sources if key in clips and clips[key].text == text]
        if candidates:
            chosen[key] = max(
                candidates,
                key=lambda take: (
                    take.finding() is None,
                    take.matches(exact=False),
                    take.matches(exact=True),
                ),
            )
    output.mkdir(parents=True)
    for key, take in chosen.items():
        shutil.copyfile(take.folder / f"{key}.mp3", output / f"{key}.mp3")
    save_review(output / "review.json", {key: take.entry for key, take in chosen.items()})
    for index, name in enumerate(HEARINGS):
        records = {key: take.records[index] for key, take in chosen.items()}
        save_review(output / name, {key: record for key, record in records.items() if record})
    return chosen


def bind_files(paths: Iterable[Path], app_id: str, silent: Iterable[str], output: Path) -> None:
    """Bind the clips of each game file and save the texts still to record."""
    clips = read_json(audio_dir(app_id) / "manifest.json")["clips"]
    approved = {key: clip["text"] for key, clip in clips.items()}
    quiet: dict[str, set[str]] = {}
    for entry in silent:
        game_id, _, form = entry.partition(":")
        quiet.setdefault(game_id, set()).add(form)
    games = {path: read_json(path) for path in paths}
    if unknown := quiet.keys() - {game["id"] for game in games.values()}:
        raise DataError(f"--silent names no game given: {', '.join(sorted(unknown))}")
    texts: dict[str, str] = {}
    for game in games.values():
        texts |= bind(game, approved, quiet.get(game["id"], ()))
    for path, game in games.items():
        path.write_text(json.dumps(game, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    todo = {key: text for key, text in texts.items() if approved.get(key) != text}
    save_review(output, todo)
    print(f"{len(texts)} clips bound; {len(todo)} to record, listed in {output}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--app", default=default_app_id(), help="registered app ID")
    commands = parser.add_subparsers(dest="command", required=True)
    binding = commands.add_parser("bind", help="write clip keys into draft games")
    binding.add_argument("games", type=Path, nargs="+", help="game.json files, changed in place")
    binding.add_argument("--texts", type=Path, required=True, help="JSON to write: clips to record")
    binding.add_argument(
        "--silent",
        action="append",
        default=[],
        metavar="GAME:FORM",
        help="leave the choices of a form (game-id:3b) or a game's tiles (game-id:tiles) silent",
    )
    doubting = commands.add_parser("doubts", help="list the clips whose hearings need judgment")
    doubting.add_argument("review", type=Path, help="a transcribed and language-checked folder")
    doubting.add_argument("--texts", type=Path, help="JSON to write: the listed clips, to retake")
    picking = commands.add_parser("pick", help="gather the best take of each clip")
    picking.add_argument("output", type=Path, help="new review folder")
    picking.add_argument(
        "folders", type=Path, nargs="+", help="review folders; the first wins ties"
    )
    picking.add_argument("--texts", type=Path, required=True, help="the JSON written by bind")
    for command in (doubting, picking):
        command.add_argument(
            "--exact",
            action="store_true",
            help="compare letter for letter, for games on endings: « petite » is not « petit »",
        )
    args = parser.parse_args()
    try:
        if args.command == "bind":
            bind_files(args.games, args.app, args.silent, args.texts)
            return 0
        language = languages.speech_for_app(args.app)
        if args.command == "doubts":
            found = print_doubts(takes(args.review, language).values(), exact=args.exact)
            if args.texts:
                save_review(args.texts, {take.key: take.text for take in found})
            return 1 if found else 0
        texts = read_texts(args.texts)
        chosen = pick(texts, args.folders, args.output, language)
        found = print_doubts(chosen.values(), exact=args.exact)
        if missing := [key for key in texts if key not in chosen]:
            print(f"No take of the current text: {', '.join(missing)}", file=sys.stderr)
        return 1 if found or missing else 0
    except (OSError, DataError) as error:
        print(error, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
