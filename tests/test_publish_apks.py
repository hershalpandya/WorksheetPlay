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
from app_registry import (
    REPO,
    load_registry,  # noqa: E402
)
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
    def test_bundled_games_markdown_renders_the_published_apps_in_grade_order(self) -> None:
        repo = Path(__file__).resolve().parents[1]
        etoiles = json.loads(
            (repo / "app/src/petitsPas/assets/games/compter-les-etoiles.json").read_text(
                encoding="utf-8"
            )
        )
        markdown = publish_apks.bundled_games_markdown()
        self.assertIn("## Bundled games", markdown)
        self.assertIn("<code>petits-pas.apk</code>", markdown)
        self.assertNotIn("proef-app", markdown)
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

    def test_a_test_only_app_is_built_by_gradle_but_never_published(self) -> None:
        self.assertIn("proef-app", [app.id for app in load_registry().built_apps()])
        self.assertEqual(["petits-pas"], [app.id for app in publish_apks.built_apps()])

        family = publish_apks.family_certificate()
        calls: list[list[str | Path]] = []

        def fake_run(cmd: list[str | Path], **_: object) -> subprocess.CompletedProcess[str]:
            calls.append(cmd)
            return subprocess.CompletedProcess(cmd, 0)

        with (
            tempfile.TemporaryDirectory() as directory,
            patch.dict("os.environ", {"ANDROID_HOME": "/sdk"}),
            patch.object(
                publish_apks,
                "inspect_apk_details",
                return_value=ApkInfo("be.hershalpandya.appforkids", 610, "1.0.0", [family]),
            ),
        ):
            publish_apks.build(Path(directory), 610, "refs/tags/v1.0.0", SHA, run=fake_run)

        built = [str(cmd[cmd.index("--app") + 1]) for cmd in calls]
        self.assertEqual(["petits-pas"], built)

    def test_build_passes_version_name_and_skips_unbuilt_apps(self) -> None:
        repo = Path(__file__).resolve().parents[1]
        built_app = SimpleNamespace(id="petits-pas", folder=repo / "app/src/petitsPas")
        unbuilt_app = SimpleNamespace(id="future-app", folder=repo / "app/src/none")
        family = publish_apks.family_certificate()
        calls: list[list[str | Path]] = []

        def fake_run(cmd: list[str | Path], **_: object) -> subprocess.CompletedProcess[str]:
            calls.append(cmd)
            return subprocess.CompletedProcess(cmd, 0)

        with (
            tempfile.TemporaryDirectory() as directory,
            patch.dict("os.environ", {"ANDROID_HOME": "/sdk"}),
            patch.object(publish_apks, "built_apps", return_value=[built_app]),
            patch.object(
                publish_apks,
                "inspect_apk_details",
                return_value=ApkInfo("be.hershalpandya.appforkids", 610, "1.0.0", [family]),
            ),
        ):
            self.assertFalse(unbuilt_app.folder.is_dir())
            publish_apks.build(Path(directory), 610, "refs/tags/v1.0.0", SHA, run=fake_run)

        self.assertEqual(1, len(calls))
        cmd = [str(part) for part in calls[0]]
        self.assertIn("--version-name", cmd)
        self.assertEqual("1.0.0", cmd[cmd.index("--version-name") + 1])

    def test_the_play_bundle_continues_the_version_codes_and_needs_the_upload_key(self) -> None:
        calls: list[list[str]] = []

        def fake_run(cmd: list[str | Path], **_: object) -> subprocess.CompletedProcess[str]:
            calls.append([str(part) for part in cmd])
            return subprocess.CompletedProcess(cmd, 0)

        upload = "a" * 64
        cases = (
            (upload, upload, None),
            (upload, publish_apks.family_certificate(), "upload key"),
            (None, upload, "setup-upload-key"),
        )
        for pinned, certificate, message in cases:
            with (
                self.subTest(pinned=pinned, certificate=certificate),
                tempfile.TemporaryDirectory() as folder,
                patch.object(publish_apks, "UPLOAD_CERTIFICATE", Path(folder) / "upload.sha256"),
                patch.object(publish_apks, "bundle_certificates", return_value=[certificate]),
            ):
                if pinned:
                    publish_apks.UPLOAD_CERTIFICATE.write_text(f"{pinned}\n", encoding="ascii")
                if message is None:
                    publish_apks.build_play(Path("/out"), 610, "refs/heads/main", SHA, fake_run)
                else:
                    with self.assertRaisesRegex(publish_apks.PublishError, message):
                        publish_apks.build_play(Path("/out"), 610, "refs/heads/main", SHA, fake_run)

        command = calls[0][2:]
        self.assertEqual(["bundle", "--app", "petits-pas", "--version-code", "610"], command[:5])
        self.assertEqual(str(Path("/out/petits-pas.aab")), command[-1])

    def test_publish_rolling_main_sets_prerelease_and_not_latest(self) -> None:
        recorded_calls: list[tuple[str, ...]] = []
        recorded_notes: list[str] = []

        def fake_gh(
            *args: str, check: bool = True, run: object = None
        ) -> subprocess.CompletedProcess[str]:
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

        def fake_gh(
            *args: str, check: bool = True, run: object = None
        ) -> subprocess.CompletedProcess[str]:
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

        def fake_gh(
            *args: str, check: bool = True, run: object = None
        ) -> subprocess.CompletedProcess[str]:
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

        def fake_gh(
            *args: str, check: bool = True, run: object = None
        ) -> subprocess.CompletedProcess[str]:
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


class Recorder:
    """A fake subprocess runner that records commands and answers by prefix."""

    def __init__(self, failing: tuple[str, ...] = ()) -> None:
        self.commands: list[list[str]] = []
        self.failing = failing

    def __call__(
        self, command: list[object], /, **options: object
    ) -> subprocess.CompletedProcess[str]:
        words = [str(part) for part in command]
        self.commands.append(words)
        failed = bool(self.failing) and tuple(words[1 : 1 + len(self.failing)]) == self.failing
        if failed and options.get("check"):
            raise subprocess.CalledProcessError(1, words, stderr="boom")
        return subprocess.CompletedProcess(words, 1 if failed else 0, stdout="", stderr="")


class CommandRunnerTest(unittest.TestCase):
    def test_gh_runs_the_gh_cli_capturing_text(self) -> None:
        seen: list[tuple[list[object], dict[str, object]]] = []

        def run(command: list[object], /, **options: object) -> subprocess.CompletedProcess[str]:
            seen.append((command, options))
            return subprocess.CompletedProcess([], 0, stdout="x")

        publish_apks.gh("api", "x", check=False, run=run)
        self.assertEqual(
            [(["gh", "api", "x"], {"check": False, "capture_output": True, "text": True})], seen
        )

    def test_move_tag_patches_an_existing_tag_by_force(self) -> None:
        run = Recorder()
        publish_apks.move_tag("latest", SHA, run=run)
        self.assertEqual(
            [
                ["gh", "api", "repos/{owner}/{repo}/git/ref/tags/latest"],
                [
                    "gh",
                    "api",
                    "-X",
                    "PATCH",
                    "repos/{owner}/{repo}/git/refs/tags/latest",
                    "-f",
                    f"sha={SHA}",
                    "-F",
                    "force=true",
                ],
            ],
            run.commands,
        )

    def test_move_tag_creates_a_missing_tag(self) -> None:
        run = Recorder(failing=("api", "repos/{owner}/{repo}/git/ref/tags/latest"))
        publish_apks.move_tag("latest", SHA, run=run)
        self.assertEqual(
            [
                "gh",
                "api",
                "repos/{owner}/{repo}/git/refs",
                "-f",
                "ref=refs/tags/latest",
                "-f",
                f"sha={SHA}",
            ],
            run.commands[1],
        )

    def test_move_tag_surfaces_a_failed_update(self) -> None:
        run = Recorder(failing=("api", "-X"))
        with self.assertRaises(subprocess.CalledProcessError):
            publish_apks.move_tag("latest", SHA, run=run)

    def test_upsert_release_creates_a_new_release_and_removes_its_notes_file(self) -> None:
        run = Recorder()
        publish_apks.upsert_release(
            "v1.0.0", ["a.apk"], "Title", "notes", existing=False, flags=["--latest"], run=run
        )
        command = run.commands[0]
        self.assertEqual(
            ["gh", "release", "create", "v1.0.0", "a.apk", "--verify-tag"], command[:6]
        )
        self.assertEqual("Title", command[command.index("--title") + 1])
        self.assertEqual("--latest", command[-1])
        self.assertFalse(Path(command[command.index("--notes-file") + 1]).exists())

    def test_upsert_release_uploads_then_edits_an_existing_release(self) -> None:
        run = Recorder()
        publish_apks.upsert_release(
            "v1.0.0", ["a.apk"], None, None, existing=True, flags=["--prerelease=false"], run=run
        )
        self.assertEqual(
            [
                ["gh", "release", "upload", "v1.0.0", "a.apk", "--clobber"],
                ["gh", "release", "edit", "v1.0.0", "--draft=false", "--prerelease=false"],
            ],
            run.commands,
        )

    def test_upsert_release_removes_notes_file_when_gh_fails(self) -> None:
        run = Recorder(failing=("release", "create"))
        with self.assertRaises(subprocess.CalledProcessError):
            publish_apks.upsert_release(
                "v1.0.0", ["a.apk"], None, "n", existing=False, flags=[], run=run
            )
        notes = Path(run.commands[0][run.commands[0].index("--notes-file") + 1])
        self.assertFalse(notes.exists())

    def test_build_refuses_a_bad_ref_before_running_anything(self) -> None:
        run = Recorder()
        with (
            tempfile.TemporaryDirectory() as directory,
            self.assertRaisesRegex(publish_apks.PublishError, "publish only from main"),
        ):
            publish_apks.build(Path(directory), 1, "refs/heads/feature", SHA, run=run)
        self.assertEqual([], run.commands)

    def test_build_rejects_an_apk_with_the_wrong_signature_or_version(self) -> None:
        app = SimpleNamespace(id="petits-pas", folder=Path(__file__).parent)
        family = publish_apks.family_certificate()
        cases = (("0" * 64, "1.0.0", "family key"), (family, "9.9.9", "expected versionName"))
        for certificate, version, message in cases:
            with (
                self.subTest(message=message),
                tempfile.TemporaryDirectory() as directory,
                patch.dict("os.environ", {"ANDROID_HOME": "/sdk"}),
                patch.object(publish_apks, "built_apps", return_value=[app]),
                patch.object(
                    publish_apks,
                    "inspect_apk_details",
                    return_value=ApkInfo("id", 1, version, [certificate]),
                ),
                self.assertRaisesRegex(publish_apks.PublishError, message),
            ):
                publish_apks.build(Path(directory), 1, "refs/tags/v1.0.0", SHA, run=Recorder())

    def test_build_stops_when_the_release_script_fails(self) -> None:
        app = SimpleNamespace(id="petits-pas", folder=Path(__file__).parent)
        with (
            tempfile.TemporaryDirectory() as directory,
            patch.dict("os.environ", {"ANDROID_HOME": "/sdk"}),
            patch.object(publish_apks, "built_apps", return_value=[app]),
            self.assertRaises(subprocess.CalledProcessError),
        ):
            publish_apks.build(
                Path(directory),
                1,
                "refs/tags/v1.0.0",
                SHA,
                run=Recorder(failing=(str(REPO / "scripts/release.py"),)),
            )

    def test_publish_refuses_a_moved_main_without_touching_the_release(self) -> None:
        calls: list[tuple[str, ...]] = []

        def fake_gh(
            *args: str, check: bool = True, run: object = None
        ) -> subprocess.CompletedProcess[str]:
            calls.append(args)
            return _gh_result("f" * 40 + "\n")

        with tempfile.TemporaryDirectory() as directory:
            (Path(directory) / "a.apk").write_bytes(b"apk")
            with patch.object(publish_apks, "gh", side_effect=fake_gh):
                publish_apks.publish(Path(directory), "refs/heads/main", SHA, 1)
        self.assertEqual([("api", "repos/{owner}/{repo}/commits/main", "--jq", ".sha")], calls)

    def test_publish_refuses_a_bad_ref_before_calling_gh(self) -> None:
        with (
            patch.object(publish_apks, "gh") as gh,
            self.assertRaises(publish_apks.PublishError),
        ):
            publish_apks.publish(Path("."), "refs/heads/feature", SHA, 1)
        gh.assert_not_called()


if __name__ == "__main__":
    unittest.main()
