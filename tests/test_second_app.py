"""A second app, made up for the test, goes through what an app in another language needs.

It is Indian English, written to a temporary folder and registry: no shipped content."""

import functools
import hashlib
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import app_registry  # noqa: E402
import gemini_speech  # noqa: E402
import languages  # noqa: E402
import read_aloud  # noqa: E402
from app_strings import AppStrings  # noqa: E402
from heard_clips import FILE_NAME, LANGUAGE_CHECK, HeardClips  # noqa: E402
from jsonio import DataError  # noqa: E402
from language_packs.en import INDIAN_ENGLISH  # noqa: E402
from release import context_for, package_catalogue, receipt  # noqa: E402
from worksheet_intake import resolve_intake  # noqa: E402

MP3_FRAME = bytes.fromhex("fff364c4") + bytes(140)
CLIP = "game-count-and-match-title"
CLASSES = [f"Class {number}" for number in range(1, 6)]
GAME = {
    "app": "sample-app",
    "schemaVersion": 2,
    "id": "count-and-match",
    "revision": 1,
    "year": "Class 1",
    "type": "matching",
    "vocabularyVersion": 1,
    "classification": [{"subject": "mathematics", "topics": ["counting"]}],
    "title": "Count and match",
    "objective": "Match stars to numbers.",
    "instructions": "Tap the stars. Tap the number.",
    "workedExample": "Example: one star and 1.",
    "completionMessage": "You counted all the stars!",
    "pairs": [
        {
            "left": "★" * number,
            "right": str(number),
            "correctFeedback": f"You counted {number} stars!",
            "retryFeedback": "Count the stars one by one.",
        }
        for number in (2, 3)
    ],
}
STRINGS = """<resources>
  <string name="subject_topics">%1$s: %2$s</string>
  <string name="topic_separator">", "</string>
  <string name="subject_separator">" · "</string>
  <string name="unclassified">Unsorted</string>
  <plurals name="points_won">
    <item quantity="one">+%1$d point · Score: %2$d/%3$d</item>
    <item quantity="other">+%1$d points · Score: %2$d/%3$d</item>
  </plurals>
</resources>
"""


def write(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = data if isinstance(data, str) else json.dumps(data, ensure_ascii=False)
    path.write_text(text, encoding="utf-8")


class SecondAppTest(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        # The real path, as macOS names a link and the audio check would not see an app's folder.
        self.root = Path(temporary.name).resolve()
        self.registry_file = self.root / "apps.json"
        data = json.loads(app_registry.REGISTRY.read_text(encoding="utf-8"))
        data["apps"].append(
            {
                "id": "sample-app",
                "name": "Sample App",
                "applicationId": "org.example.sample",
                "locale": "en-IN",
                "schoolSystem": "cbse",
                "grades": CLASSES,
                "draftGrades": CLASSES,
            }
        )
        data["routes"].append(
            {
                "sourceLanguage": "en",
                "app": "sample-app",
                "enabled": True,
                "requiresAdaptation": False,
                "reviewRequirements": ["indian-english-language-review", "cbse-grade-fit"],
            }
        )
        write(self.registry_file, data)
        load = functools.partial(app_registry.load_registry, self.registry_file)
        for patcher in (
            patch.object(app_registry, "load_registry", load),
            patch.object(app_registry, "APP_SOURCES", self.root),
        ):
            patcher.start()
        app_registry.registry.cache_clear()
        # Cleanups run last first: the patches stop, then the cached registry is dropped.
        self.addCleanup(app_registry.registry.cache_clear)
        self.addCleanup(patch.stopall)
        self.app = app_registry.registry().app("sample-app")

    def write_app(self) -> None:
        vocabulary = {
            "version": 1,
            "subjects": {
                "mathematics": {"label": "Maths", "topics": {"counting": "Counting"}},
            },
        }
        classification = self.app.assets / "classification-v1.json"
        write(classification, vocabulary)
        digest = hashlib.sha256(classification.read_bytes()).hexdigest()
        write(self.app.folder / "vocabulary-digests.json", {"1": digest})
        write(self.app.folder / "res/values/strings.xml", STRINGS)
        write(self.app.assets / "games/catalogue.json", {"games": [f"{GAME['id']}.json"]})
        write(self.app.assets / f"games/{GAME['id']}.json", GAME)
        write(self.app.folder / "starter-approvals.json", {GAME["id"]: receipt(GAME)["sha256"]})

    def write_clip(self, heard: str) -> None:
        audio = self.app.assets / "audio"
        audio.mkdir(parents=True, exist_ok=True)
        (audio / f"{CLIP}.mp3").write_bytes(MP3_FRAME * 40)
        settings = gemini_speech.GeminiEngine().live_settings(
            INDIAN_ENGLISH, gemini_speech.FLASH_MODEL
        )
        approval = {
            "text": GAME["title"],
            "settings": settings,
            "by": "Reviewer",
            "date": "2026-12-14",
            "sha256": hashlib.sha256(MP3_FRAME * 40).hexdigest(),
            "languageCheck": {
                "engine": "gemini",
                "model": "gemini-3.5-flash-lite",
                "heard": heard,
                "date": "2026-12-14",
            },
        }
        clip = {"text": GAME["title"], "settings": settings, "approval": approval}
        write(audio / "manifest.json", {"required": {}, "clips": {CLIP: clip}})
        hearing = {
            "sha256": approval["sha256"],
            "transcript": GAME["title"],
            "language": heard,
            "date": "2026-12-14",
        }
        HeardClips(self.app.folder / FILE_NAME).save(LANGUAGE_CHECK, {CLIP: hearing})

    def test_its_voice_typography_and_plurals_are_english(self) -> None:
        self.write_app()
        self.assertIs(languages.speech_for_app("sample-app"), INDIAN_ENGLISH)
        self.assertIsNone(languages.typography_failure(self.app, {"prompt": "How many?"}))
        self.assertIn(
            "en-IN typography",
            str(languages.typography_failure(self.app, {"prompt": "How many ?"})),
        )
        strings = AppStrings.load(self.app)
        # English counts 0 as many.
        self.assertEqual("+0 points · Score: 4/20", strings.quantity("points_won", 0, 0, 4, 20))
        self.assertEqual("+1 point · Score: 5/20", strings.quantity("points_won", 1, 1, 5, 20))

    def test_the_audio_check_accepts_english_and_refuses_french(self) -> None:
        self.write_app()
        audio = read_aloud.audio_dir("sample-app")
        self.write_clip("en")
        read_aloud.check(audio, INDIAN_ENGLISH, require_language_check=True)
        self.write_clip("fr")
        with self.assertRaisesRegex(DataError, "heard 'fr', expected 'en'"):
            read_aloud.check(audio, INDIAN_ENGLISH, require_language_check=True)

    @unittest.skipIf(
        os.environ.get("APPFORKIDS_FAST_TESTS") == "1",
        "skipped in fast test mode: audits all the shared art",
    )
    def test_its_starters_package_with_its_clips(self) -> None:
        self.write_app()
        self.write_clip("en")
        out = self.root / "out"
        package_catalogue(out, None, context_for("sample-app"), with_media=True)
        manifest = json.loads((out / "audio/manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(list(manifest["clips"]), [CLIP])
        self.assertEqual((out / f"audio/{CLIP}.mp3").read_bytes(), MP3_FRAME * 40)
        self.assertTrue((out / f"games/{GAME['id']}.json").is_file())

    def test_a_cbse_worksheet_takes_its_own_route(self) -> None:
        request = {
            "targetApp": "Sample App",
            "sourceLanguage": "English",
            "grade": "class 2",
            "learningGoal": "Count to ten",
        }
        result = resolve_intake(request, self.registry_file)
        self.assertTrue(result["ok"], result)
        self.assertEqual(result["grade"], "Class 2")
        self.assertEqual(result["profile"]["schoolSystem"], "cbse")
        self.assertEqual(result["route"]["app"], "sample-app")
        self.assertIn("cbse-grade-fit", result["reviewRequirements"])
        for change, code in (
            ({"grade": "P1"}, "invalid_or_ambiguous"),
            ({"sourceLanguage": "fr"}, "unsupported_route"),
        ):
            with self.subTest(change=change):
                refused = resolve_intake({**request, **change}, self.registry_file)
                self.assertIn(code, [issue["code"] for issue in refused["issues"]])


if __name__ == "__main__":
    unittest.main()
