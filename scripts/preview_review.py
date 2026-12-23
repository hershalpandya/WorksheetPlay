#!/usr/bin/env python3
"""Check private, revision-bound review evidence before an app's worksheet preview."""

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

from app_registry import app_of, default_app_id, registry
from game_format import AppVocabulary
from jsonio import DataError, encoded, fields, nonempty, read_json
from release_snapshot import asset_hashes, capture, opened, verify_preview_apk
from worksheet_drafts import DraftError, check_preview, checked_draft, drafting_app, private


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _check_presentations(app_id: str, game: dict[str, Any]) -> None:
    app = registry().app(app_id)
    audio_manifest = read_json(app.assets / "audio/manifest.json")
    clips = audio_manifest.get("clips", {})

    def _visit(value: Any) -> None:
        if isinstance(value, list):
            for item in value:
                _visit(item)
        elif isinstance(value, dict):
            for role, entry in value.get("presentation", {}).items():
                if "clip" not in entry:
                    continue
                clip = clips.get(entry["clip"], {})
                text = (
                    value["choices"][int(role[7:]) - 1]
                    if role.startswith("choice-")
                    else value.get(role)
                )
                approval = clip.get("approval", {})
                if (
                    clip.get("text") != text
                    or approval.get("text") != text
                    or approval.get("settings") != clip.get("settings")
                ):
                    raise DraftError(
                        f"Audio does not match approved text and recording: {entry['clip']}"
                    )
            for item in value.values():
                _visit(item)

    _visit(game)


def asset_inputs(game: Any) -> dict[str, str]:
    """Resolve referenced art, audio and vocabulary digests via release_snapshot.capture."""
    app_id = app_of(game)
    vocabulary = AppVocabulary.for_app(app_id)
    try:
        payload = capture(game, vocabulary)["snapshot"]
    except DataError as error:
        raise DraftError(str(error)) from error
    _check_presentations(app_id, payload["game"])
    return asset_hashes(payload)


def prepare(draft: Path, evidence: Path, app: str | None = None) -> None:
    app = app or default_app_id()
    private(evidence)
    game = checked_draft(read_json(draft), draft, app)
    assets = asset_inputs(game)
    lenses = ["answers", "gradeFit", "regionalWording", "language"]
    if any(key.startswith("audio/") for key in assets):
        lenses.append("pronunciation")
    template = {
        "app": app,
        "game": game["id"],
        "revision": game["revision"],
        "grade": game["year"],
        "draftSha256": sha(draft),
        "assets": assets,
        "reviews": {lens: {"reviewer": "", "notes": ""} for lens in lenses},
        "findings": [],
    }
    with evidence.open("x", encoding="utf-8") as output:
        json.dump(template, output, ensure_ascii=False, indent=2)
        output.write("\n")


def check(draft: Path, evidence: Path, app: str, apk: Path | None = None) -> None:
    profile = drafting_app(app)
    check_preview(draft)
    game = checked_draft(read_json(draft), draft, app)
    private(evidence)
    review = read_json(evidence)
    fields(
        review,
        {"app", "game", "revision", "grade", "draftSha256", "assets", "reviews", "findings"},
        set(),
        evidence,
    )
    if (
        review["app"],
        review["game"],
        review["revision"],
        review["grade"],
        review["draftSha256"],
    ) != (app, game["id"], game["revision"], game["year"], sha(draft)):
        raise DraftError("Review evidence does not match this app and exact draft revision.")
    vocabulary = AppVocabulary.for_app(app)
    snapshot = capture(game, vocabulary)
    payload = snapshot["snapshot"]
    _check_presentations(app, payload["game"])
    assets = asset_hashes(payload)
    if review["assets"] != assets:
        raise DraftError("Review evidence does not match the current referenced assets.")
    if apk is not None:
        try:
            verify_preview_apk(snapshot, vocabulary, apk)
        except DataError as error:
            raise DraftError(str(error)) from error
    required = {"answers", "gradeFit", "regionalWording", "language"}
    if any(key.startswith("audio/") for key in assets):
        required.add("pronunciation")
    reviews = review["reviews"]
    if not isinstance(reviews, dict) or set(reviews) != required:
        raise DraftError("Review evidence must cover: " + ", ".join(sorted(required)))
    for lens, entry in reviews.items():
        fields(entry, {"reviewer", "notes"}, set(), lens)
        nonempty(entry["reviewer"], f"{lens}.reviewer")
        nonempty(entry["notes"], f"{lens}.notes")
    if not isinstance(review["findings"], list):
        raise DraftError("Review findings must be an array.")
    for finding in review["findings"]:
        fields(finding, {"description", "severity", "disposition"}, set(), "finding")
        nonempty(finding["description"], "finding.description")
        if finding["severity"] not in ("blocking", "preference") or finding["disposition"] not in (
            "fixed",
            "declined",
            "unresolved",
        ):
            raise DraftError("Invalid finding severity or disposition.")
        if finding["severity"] == "blocking" and finding["disposition"] != "fixed":
            raise DraftError(
                "Resolve every finding that could misteach or break play before preview."
            )
    print(f"Reviewed {game['id']}@{game['revision']} for {profile.name}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--app", default=default_app_id())
    parser.add_argument(
        "--prepare", action="store_true", help="write an uncompleted private review template"
    )
    parser.add_argument("--review", type=Path, required=True)
    parser.add_argument("--apk", type=Path, help="also verify assets in the installed APK")
    parser.add_argument("--aapt2", type=Path, help="check the installed APK classification strings")
    parser.add_argument("--freeze", type=Path, help="write the verified preview snapshot")
    parser.add_argument("--game-output", type=Path, help="write the game to load on the device")
    parser.add_argument("draft", type=Path)
    args = parser.parse_args()
    try:
        if args.prepare:
            prepare(args.draft, args.review, args.app)
        else:
            check(args.draft, args.review, args.app, args.apk)
            if args.freeze:
                if args.apk is None or args.game_output is None or args.aapt2 is None:
                    raise DraftError(
                        "Freezing requires the installed APK, aapt2 and a game output path"
                    )
                vocabulary = AppVocabulary.for_app(args.app)
                evidence = read_json(args.review)
                draft_bytes = args.draft.read_bytes()
                if hashlib.sha256(draft_bytes).hexdigest() != evidence["draftSha256"]:
                    raise DraftError("Draft changed during preview preparation")
                snapshot = capture(json.loads(draft_bytes), vocabulary)
                payload = opened(snapshot, vocabulary)
                if asset_hashes(payload) != evidence["assets"]:
                    raise DraftError("Referenced assets changed during preview preparation")
                verify_preview_apk(snapshot, vocabulary, args.apk, aapt2=args.aapt2)
                args.game_output.write_bytes(encoded(payload["game"]))
                args.freeze.write_bytes(encoded(snapshot))
    except (
        DraftError,
        DataError,
        OSError,
        ValueError,
        KeyError,
        TypeError,
        subprocess.CalledProcessError,
    ) as error:
        print(f"Preview review: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
