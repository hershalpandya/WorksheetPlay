"""Check release policy rules, notes generation, and GitHub release publishing."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import publish_apks
from release import ApkInfo

SHA = "0123456789abcdef0123456789abcdef01234567"


def _gh_result(stdout: str = "", returncode: int = 0) -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess(["gh"], returncode, stdout=stdout, stderr="")


class RefAndVersionNameTest(unittest.TestCase):
    def test_valid_semver_tags_and_main_produce_version_names(self) -> None:
        self.assertEqual("main-0123456", publish_apks.version_name_for_ref("refs/heads/main", SHA))
        self.assertEqual("0.1.0", publish_apks.version_name_for_ref("refs/tags/v0.1.0", SHA))
        self.assertEqual("1.0.0", publish_apks.version_name_for_ref("refs/tags/v1.0.0", SHA))
        self.assertEqual("12.34.56", publish_apks.version_name_for_ref("refs/tags/v12.34.56", SHA))

    def test_invalid_refs_and_tags_are_refused(self) -> None:
        for bad_ref in (
            "refs/heads/feature",
            "refs/tags/v3",
            "refs/tags/v1.0",
            "refs/tags/v01.0.0",
            "refs/tags/v1.0.0-rc.1",
            "refs/tags/vfoo",
            "refs/tags/latest",
            "refs/tags/1.0.0",
        ):
            with (
                self.subTest(ref=bad_ref),
                self.assertRaisesRegex(publish_apks.PublishError, "vMAJOR\\.MINOR\\.PATCH"),
            ):
                publish_apks.check_ref(bad_ref, SHA)

    def test_invalid_sha_is_refused(self) -> None:
        for bad_sha in ("short", "z" * 40, ""):
            with (
                self.subTest(sha=bad_sha),
                self.assertRaisesRegex(publish_apks.PublishError, "commit SHA"),
            ):
                publish_apks.version_name_for_ref("refs/heads/main", bad_sha)

    def test_tag_off_main_is_refused(self) -> None:
        with (
            patch.object(publish_apks, "gh", return_value=_gh_result("ahead\n")),
            self.assertRaisesRegex(publish_apks.PublishError, "not on main"),
        ):
            publish_apks.check_ref("refs/tags/v1.0.0", SHA)

    def test_tag_on_main_is_accepted(self) -> None:
        with patch.object(publish_apks, "gh", return_value=_gh_result("behind\n")):
            publish_apks.check_ref("refs/tags/v1.0.0", SHA)


class PreviousTagSelectionTest(unittest.TestCase):
    def test_prefers_newest_semver_over_legacy_and_ignores_rolling_or_drafts(self) -> None:
        releases = [
            {"tag_name": "latest", "draft": False, "prerelease": True},
            {"tag_name": "v2.0.0", "draft": True, "prerelease": False},
            {"tag_name": "v1.2.0", "draft": False, "prerelease": True},
            {"tag_name": "v1.0.0", "draft": False, "prerelease": False},
            {"tag_name": "v1.1.0", "draft": False, "prerelease": False},
            {"tag_name": "v2", "draft": False, "prerelease": False},
            {"tag_name": "v1", "draft": False, "prerelease": False},
        ]
        self.assertEqual("v1.1.0", publish_apks.select_previous_tag(releases, "latest"))
        self.assertEqual("v1.0.0", publish_apks.select_previous_tag(releases, "v1.1.0"))

    def test_falls_back_to_highest_legacy_tag_before_first_semver_release(self) -> None:
        releases = [
            {"tag_name": "latest", "draft": False, "prerelease": False},
            {"tag_name": "v2", "draft": False, "prerelease": False},
            {"tag_name": "v1", "draft": False, "prerelease": False},
        ]
        self.assertEqual("v2", publish_apks.select_previous_tag(releases, "v1.0.0"))
        self.assertEqual("v2", publish_apks.select_previous_tag(releases, "latest"))

    def test_returns_none_when_no_prior_versioned_release_exists(self) -> None:
        releases = [{"tag_name": "latest", "draft": False, "prerelease": True}]
        self.assertIsNone(publish_apks.select_previous_tag(releases, "v1.0.0"))

    def test_older_semver_tag_never_picks_newer_semver_tag(self) -> None:
        releases = [
            {"tag_name": "v1.1.0", "draft": False, "prerelease": False},
            {"tag_name": "v2", "draft": False, "prerelease": False},
        ]
        self.assertEqual("v2", publish_apks.select_previous_tag(releases, "v1.0.1"))
        self.assertIsNone(publish_apks.select_previous_tag(releases[:1], "v1.0.1"))


class NotesGenerationTest(unittest.TestCase):
    def test_bundled_games_markdown_renders_all_built_apps_in_grade_order(self) -> None:
        repo = Path(__file__).resolve().parents[1]
        etoiles = json.loads(
            (repo / "app/src/petitsPas/assets/games/compter-les-etoiles.json").read_text(
                encoding="utf-8"
            )
        )
        markdown = publish_apks.bundled_games_markdown()
        self.assertIn("## Bundled games", markdown)
        self.assertIn("<code>petits-pas.apk</code>", markdown)
        self.assertIn("<code>kleine-stapjes.apk</code>", markdown)
        self.assertIn("<code>little-steps.apk</code>", markdown)
        self.assertIn(
            f"| P1 | Les étoiles à compter (`compter-les-etoiles`) | r{etoiles['revision']} |",
            markdown,
        )
        self.assertLess(
            markdown.index("| P1 |"),
            markdown.index("| P3 |"),
        )

    def test_compose_release_notes_tagged_and_rolling(self) -> None:
        tagged = publish_apks.compose_release_notes(
            "v1.0.0",
            SHA,
            610,
            "1.0.0",
            is_rolling=False,
            tag_message="Solar system & multiplication packs",
            pr_notes="## What's Changed\n* Fix audio leak (#257)",
            games_markdown="## Bundled games\n\n<details/>",
        )
        self.assertIn("Family-signed APKs for **v1.0.0**", tagged)
        self.assertIn("`versionName` `1.0.0`, Android `versionCode` `610`", tagged)
        self.assertIn("## Highlights\n\nSolar system & multiplication packs", tagged)
        self.assertIn("## What's Changed\n* Fix audio leak (#257)", tagged)
        self.assertIn("## Bundled games\n\n<details/>", tagged)

        rolling = publish_apks.compose_release_notes(
            "latest",
            SHA,
            611,
            "main-0123456",
            is_rolling=True,
            tag_message="ignored on rolling",
            pr_notes="",
            games_markdown="",
            built_date="2026-12-14",
        )
        self.assertIn("Rolling pre-release from `main`", rolling)
        self.assertIn("built 2026-12-14", rolling)
        self.assertNotIn("## Highlights", rolling)
        self.assertNotIn("## Bundled games", rolling)


class BuildAndPublishTest(unittest.TestCase):
    def test_an_empty_build_publishes_nothing(self) -> None:
        with (
            tempfile.TemporaryDirectory() as directory,
            self.assertRaisesRegex(publish_apks.PublishError, "no APKs"),
        ):
            publish_apks.publish(Path(directory), "refs/heads/main", SHA, 101)

    def test_only_the_family_certificate_is_accepted(self) -> None:
        family = publish_apks.family_certificate()
        publish_apks.require_family_signature(Path("a.apk"), [family])
        with self.assertRaisesRegex(publish_apks.PublishError, "family key"):
            publish_apks.require_family_signature(Path("a.apk"), ["0" * 64])

    def test_build_passes_version_name_and_skips_unbuilt_apps(self) -> None:
        repo = Path(__file__).resolve().parents[1]
        built_app = SimpleNamespace(id="petits-pas", folder=repo / "app/src/petitsPas")
        unbuilt_app = SimpleNamespace(id="future-app", folder=repo / "app/src/none")
        family = publish_apks.family_certificate()
        calls: list[list[str | Path]] = []

        def fake_run(
            cmd: list[str | Path], check: bool = False
        ) -> subprocess.CompletedProcess[str]:
            calls.append(cmd)
            return subprocess.CompletedProcess(cmd, 0)

        with (
            tempfile.TemporaryDirectory() as directory,
            patch.dict("os.environ", {"ANDROID_HOME": "/sdk"}),
            patch.object(publish_apks, "built_apps", return_value=[built_app]),
            patch.object(subprocess, "run", side_effect=fake_run),
            patch.object(
                publish_apks,
                "inspect_apk_details",
                return_value=ApkInfo("be.hershalpandya.appforkids", 610, "1.0.0", [family]),
            ),
        ):
            self.assertFalse(unbuilt_app.folder.is_dir())
            publish_apks.build(Path(directory), 610, "refs/tags/v1.0.0", SHA)

        self.assertEqual(1, len(calls))
        cmd = [str(part) for part in calls[0]]
        self.assertIn("--version-name", cmd)
        self.assertEqual("1.0.0", cmd[cmd.index("--version-name") + 1])

    def test_publish_rolling_main_sets_prerelease_and_not_latest(self) -> None:
        recorded_calls: list[tuple[str, ...]] = []
        recorded_notes: list[str] = []

        def fake_gh(*args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
            recorded_calls.append(args)
            if args[:2] == ("api", "repos/{owner}/{repo}/commits/main"):
                return _gh_result(f"{SHA}\n")
            if args[:2] == ("api", "repos/{owner}/{repo}/git/ref/tags/latest"):
                return _gh_result("")
            if args[:2] == ("api", "--paginate"):
                return _gh_result(
                    json.dumps({"tag_name": "v2", "draft": False, "prerelease": False}) + "\n"
                )
            if args[:3] == ("api", "--method", "POST"):
                return _gh_result("## What's Changed\n* Fix release policy\n")
            if args[:2] == ("release", "view"):
                return _gh_result(
                    json.dumps({"body": "old", "isDraft": False, "name": "Latest build of main"})
                )
            if args[:2] == ("release", "edit"):
                notes_path = Path(args[args.index("--notes-file") + 1])
                recorded_notes.append(notes_path.read_text(encoding="utf-8"))
            return _gh_result()

        with tempfile.TemporaryDirectory() as directory:
            (Path(directory) / "petits-pas.apk").write_bytes(b"apk")
            with (
                patch.object(publish_apks, "gh", side_effect=fake_gh),
                patch.object(
                    publish_apks, "bundled_games_markdown", return_value="## Bundled games\n\nok"
                ),
            ):
                publish_apks.publish(Path(directory), "refs/heads/main", SHA, 610)

        post_call = next(c for c in recorded_calls if c[:3] == ("api", "--method", "POST"))
        self.assertIn("previous_tag_name=v2", post_call)
        edit_call = next(c for c in recorded_calls if c[:2] == ("release", "edit"))
        self.assertIn("--prerelease", edit_call)
        self.assertIn("--latest=false", edit_call)
        self.assertEqual(1, len(recorded_notes))
        self.assertIn("Rolling pre-release from `main`", recorded_notes[0])
        self.assertIn("main-0123456", recorded_notes[0])

    def test_publish_new_semver_tag_marks_latest_and_uses_highlights(self) -> None:
        recorded_calls: list[tuple[str, ...]] = []
        recorded_notes: list[str] = []

        def fake_gh(*args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
            recorded_calls.append(args)
            if args[1:2] == (f"repos/{{owner}}/{{repo}}/compare/main...{SHA}",):
                return _gh_result("identical\n")
            if args[:2] == ("release", "view"):
                return _gh_result("", returncode=1)
            if args[:2] == ("api", "--paginate"):
                return _gh_result(
                    json.dumps({"tag_name": "v2", "draft": False, "prerelease": False}) + "\n"
                )
            if args[:2] == ("api", "repos/{owner}/{repo}/git/ref/tags/v1.0.0"):
                return _gh_result(json.dumps({"object": {"type": "tag", "sha": "b" * 40}}))
            if args[:2] == ("api", f"repos/{{owner}}/{{repo}}/git/tags/{'b' * 40}"):
                return _gh_result("First SemVer release\n")
            if args[:3] == ("api", "--method", "POST"):
                return _gh_result("## What's Changed\n* Release policy\n")
            if args[:2] == ("release", "create"):
                notes_path = Path(args[args.index("--notes-file") + 1])
                recorded_notes.append(notes_path.read_text(encoding="utf-8"))
            return _gh_result()

        with tempfile.TemporaryDirectory() as directory:
            (Path(directory) / "petits-pas.apk").write_bytes(b"apk")
            with (
                patch.object(publish_apks, "gh", side_effect=fake_gh),
                patch.object(
                    publish_apks, "bundled_games_markdown", return_value="## Bundled games\n\nok"
                ),
            ):
                publish_apks.publish(Path(directory), "refs/tags/v1.0.0", SHA, 611)

        create_call = next(c for c in recorded_calls if c[:2] == ("release", "create"))
        self.assertIn("--prerelease=false", create_call)
        self.assertIn("--latest", create_call)
        self.assertIn("WorksheetPlay v1.0.0", create_call)
        self.assertIn("## Highlights\n\nFirst SemVer release", recorded_notes[0])

    def test_publish_preserves_custom_notes_on_existing_tagged_release(self) -> None:
        recorded_calls: list[tuple[str, ...]] = []

        def fake_gh(*args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
            recorded_calls.append(args)
            if args[1:2] == (f"repos/{{owner}}/{{repo}}/compare/main...{SHA}",):
                return _gh_result("identical\n")
            if args[:2] == ("release", "view"):
                return _gh_result(
                    json.dumps(
                        {"body": "Custom release notes", "isDraft": True, "name": "Custom Title"}
                    )
                )
            return _gh_result()

        with tempfile.TemporaryDirectory() as directory:
            (Path(directory) / "petits-pas.apk").write_bytes(b"apk")
            with patch.object(publish_apks, "gh", side_effect=fake_gh):
                publish_apks.publish(Path(directory), "refs/tags/v1.0.0", SHA, 612)

        upload_call = next(c for c in recorded_calls if c[:2] == ("release", "upload"))
        self.assertIn("--clobber", upload_call)
        edit_call = next(c for c in recorded_calls if c[:2] == ("release", "edit"))
        self.assertNotIn("--notes-file", edit_call)
        self.assertNotIn("--notes", edit_call)
        self.assertNotIn("--title", edit_call)
        self.assertIn("--draft=false", edit_call)
        self.assertIn("--prerelease=false", edit_call)
        self.assertIn("--latest", edit_call)

    def test_publish_populates_empty_existing_draft_on_tagged_release(self) -> None:
        recorded_calls: list[tuple[str, ...]] = []

        def fake_gh(*args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
            recorded_calls.append(args)
            if args[1:2] == (f"repos/{{owner}}/{{repo}}/compare/main...{SHA}",):
                return _gh_result("identical\n")
            if args[:2] == ("release", "view"):
                return _gh_result(json.dumps({"body": "", "isDraft": True, "name": ""}))
            if args[:2] == ("api", "--paginate"):
                return _gh_result("")
            if args[:2] == ("api", "repos/{owner}/{repo}/git/ref/tags/v1.0.0"):
                return _gh_result("", returncode=1)
            if args[:3] == ("api", "--method", "POST"):
                return _gh_result("## What's Changed\n* Something\n")
            return _gh_result()

        with tempfile.TemporaryDirectory() as directory:
            (Path(directory) / "petits-pas.apk").write_bytes(b"apk")
            with (
                patch.object(publish_apks, "gh", side_effect=fake_gh),
                patch.object(
                    publish_apks, "bundled_games_markdown", return_value="## Bundled games\n\nok"
                ),
            ):
                publish_apks.publish(Path(directory), "refs/tags/v1.0.0", SHA, 613)

        edit_call = next(c for c in recorded_calls if c[:2] == ("release", "edit"))
        self.assertIn("--notes-file", edit_call)
        self.assertIn("--latest", edit_call)


if __name__ == "__main__":
    unittest.main()
