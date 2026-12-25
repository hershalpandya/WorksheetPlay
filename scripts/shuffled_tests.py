#!/usr/bin/env python3
"""Run the release unittest suite in a reproducible shuffled order."""

import argparse
import os
import random
import sys
import unittest
from collections.abc import Iterator
from pathlib import Path

from git_env import without_git_variables


def cases(suite: unittest.TestSuite) -> Iterator[unittest.TestCase]:
    for test in suite:
        if isinstance(test, unittest.TestSuite):
            yield from cases(test)
        else:
            yield test


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", required=True, type=int, help="reproducible shuffle seed")
    parser.add_argument(
        "--fast",
        action="store_true",
        help="skip slow whole-corpus media and diagram re-audit tests",
    )
    args = parser.parse_args()
    # The commit hook runs the tests with git pointed at this repository; see git_env.
    clean = without_git_variables(os.environ)
    os.environ.clear()
    os.environ.update(clean)
    # No test may reach a real Gemini key: it would spend money here and fail in CI (#285).
    for name in ("GEMINI_API_KEY", "GEMINI_FREE_API_KEY"):
        os.environ.pop(name, None)
    for name in ("GEMINI_KEYCHAIN_ITEM", "GEMINI_FREE_KEYCHAIN_ITEM"):
        os.environ[name] = "no key in tests"
    if args.fast:
        os.environ["APPFORKIDS_FAST_TESTS"] = "1"
    tests_dir = Path(__file__).resolve().parents[1] / "tests"
    discovered = unittest.defaultTestLoader.discover(str(tests_dir), pattern="test_*.py")
    tests = list(cases(discovered))
    if not tests:
        raise SystemExit("No tests discovered")
    random.Random(args.seed).shuffle(tests)
    print(f"Running {len(tests)} tests with shuffle seed {args.seed}", flush=True)
    result = unittest.TextTestRunner(verbosity=2).run(unittest.TestSuite(tests))
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(main())
