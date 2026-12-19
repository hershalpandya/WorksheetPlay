#!/usr/bin/env python3
"""Render a publisher-owned privacy policy without logging its configuration."""

import argparse
import html
import os
import re
import sys
from pathlib import Path
from urllib.parse import quote

from app_registry import strict_json

PLACEHOLDER = re.compile(r"__(?:PRIVACY|APP)_[A-Z0-9_]+__")


def render(template: str, config: str) -> str:
    try:
        publisher_config = strict_json(config, "publisher configuration")
        name = publisher_config["publisher"].strip()
        email = publisher_config["email"].strip()
        app_names = publisher_config["app_names"]
        labels = {
            "__APP_" + app_id.upper().replace("-", "_") + "__": html.escape(label.strip())
            for app_id, label in app_names.items()
        }
        if any(c in label for label in app_names.values() for c in "%\\"):
            raise ValueError("App names cannot contain % or \\.")
    except AttributeError, KeyError, TypeError, ValueError:
        raise ValueError("Provide valid publisher, email and app_names fields.") from None

    if not name or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
        raise ValueError("Provide a publisher name and valid privacy contact email.")
    values = {
        "__PRIVACY_PUBLISHER__": html.escape(name),
        "__PRIVACY_EMAIL__": html.escape(email),
        "__PRIVACY_EMAIL_URI__": quote(email, safe="@"),
        **labels,
    }

    def replace(match: re.Match[str]) -> str:
        value = values.get(match[0])
        if not value:
            raise ValueError(f"No publisher value matches {match[0]}.")
        return value

    return PLACEHOLDER.sub(replace, template)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        template = os.environ.get("APPFORKIDS_PRIVACY_POLICY_TEMPLATE", "")
        if not template.strip():
            raise ValueError("Supply the private APPFORKIDS_PRIVACY_POLICY_TEMPLATE.")
        policy = render(template, os.environ.get("APPFORKIDS_PUBLISHER_CONFIG", ""))
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(policy, encoding="utf-8")
    except (OSError, ValueError) as error:
        print(f"Privacy policy: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
