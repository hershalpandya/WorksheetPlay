"""The environment without git's own variables.

A git hook sets GIT_DIR and GIT_INDEX_FILE, and « git -C <folder> » obeys them rather than the
folder: a test that makes a throwaway repository then writes to this one.
"""

from collections.abc import Mapping


def without_git_variables(environ: Mapping[str, str]) -> dict[str, str]:
    return {key: value for key, value in environ.items() if not key.startswith("GIT_")}
