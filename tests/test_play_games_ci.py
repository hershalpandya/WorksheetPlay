"""CI game playing: the checked dispatch request and the workflow that keeps everything else out."""

import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from play_games_ci import bundled_games, matrix  # noqa: E402

WORKFLOWS = ROOT / ".github/workflows"
BUNDLED = {"heure-4-et-demie", "compter-les-etoiles"}


def jobs(workflow: str) -> dict[str, str]:
    """Each job's text, by name."""
    body = workflow.split("\njobs:\n", 1)[1]
    parts = re.split(r"^  ([\w-]+):\n", body, flags=re.MULTILINE)
    return dict(zip(parts[1::2], parts[2::2], strict=True))


class MatrixTest(unittest.TestCase):
    def test_games_keep_their_order_without_repeats(self) -> None:
        request = {"PLAY_GAMES": " heure-4-et-demie  compter-les-etoiles heure-4-et-demie\n"}
        self.assertEqual(["heure-4-et-demie", "compter-les-etoiles"], matrix(request, BUNDLED))

    def test_anything_but_bundled_ids_is_refused(self) -> None:
        for games in ("", "  ", "inconnu", "$(id)", "a;b", "--silent", "../heure-4-et-demie"):
            with self.subTest(games=games), self.assertRaises(ValueError):
                matrix({"PLAY_GAMES": games}, BUNDLED)

    def test_a_replay_takes_one_game_and_a_strict_list(self) -> None:
        one = {"PLAY_GAMES": "heure-4-et-demie"}
        replay = {**one, "PLAY_QUESTIONS": "3,7", "PLAY_FORMS": "3b,b"}
        self.assertEqual(["heure-4-et-demie"], matrix(replay, BUNDLED))
        for name, value in (("PLAY_QUESTIONS", "0"), ("PLAY_QUESTIONS", "3 7")):
            with self.subTest(value=value), self.assertRaises(ValueError):
                matrix({**one, name: value}, BUNDLED)
        for value in ("3z", "3b;id", "3b\n"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                matrix({**one, "PLAY_FORMS": value}, BUNDLED)
        with self.assertRaises(ValueError):
            matrix({"PLAY_GAMES": " ".join(BUNDLED), "PLAY_QUESTIONS": "1"}, BUNDLED)

    def test_every_bundled_game_can_be_asked_for(self) -> None:
        bundled = bundled_games()
        self.assertEqual(
            sorted(bundled), sorted(matrix({"PLAY_GAMES": " ".join(bundled)}, bundled))
        )


class WorkflowTest(unittest.TestCase):
    def test_a_games_run_starts_no_other_job(self) -> None:
        all_jobs = jobs((WORKFLOWS / "android-apk.yml").read_text(encoding="utf-8"))
        self.assertIn("inputs.games != ''", all_jobs.pop("play-games"))
        # Both run only for a pull request: the second needs the first, which is then skipped.
        self.assertIn("if: github.event_name == 'pull_request'\n", all_jobs.pop("change-scope"))
        windows = all_jobs.pop("windows-signing")
        self.assertIn("if: needs.change-scope.outputs.windows_signing == 'true'\n", windows)
        self.assertIn("publish", all_jobs)
        for name, job in all_jobs.items():
            condition = re.search(r"^    if:(.*(?:\n      .*)*)", job, flags=re.MULTILINE)
            with self.subTest(job=name):
                self.assertIsNotNone(condition)
                assert condition is not None
                self.assertIn("!inputs.games", condition[1])

    def test_the_inputs_never_become_shell_code(self) -> None:
        workflow = (WORKFLOWS / "play-games.yml").read_text(encoding="utf-8")
        for name, job in jobs(workflow).items():
            for command in re.findall(r"run: (\|(?:\n {10}.*)+|.*)", job):
                with self.subTest(job=name, command=command):
                    self.assertNotIn("${{", command)
        self.assertNotIn("secrets.", workflow)
        self.assertNotRegex(workflow, r"(?m)^\s*[\w-]+: write")


if __name__ == "__main__":
    unittest.main()
