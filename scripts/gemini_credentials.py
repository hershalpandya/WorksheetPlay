"""Read local Gemini credentials for the media authoring tools (Free tier first, then Paid)."""

import os
import subprocess
import sys
from typing import Literal

from jsonio import DataError

Tier = Literal["free", "paid"]

FREE_ENV_VAR = "GEMINI_FREE_API_KEY"
PAID_ENV_VAR = "GEMINI_API_KEY"
FREE_KEYCHAIN_ENV = "GEMINI_FREE_KEYCHAIN_ITEM"
PAID_KEYCHAIN_ENV = "GEMINI_KEYCHAIN_ITEM"
FREE_KEYCHAIN_ITEM = "GEMINI FREE API KEY"
PAID_KEYCHAIN_ITEM = "GEMINI API KEY"


def _tier_spec(tier: Tier) -> tuple[str, str, str]:
    if tier == "free":
        return FREE_ENV_VAR, FREE_KEYCHAIN_ENV, FREE_KEYCHAIN_ITEM
    if tier == "paid":
        return PAID_ENV_VAR, PAID_KEYCHAIN_ENV, PAID_KEYCHAIN_ITEM
    raise DataError(f"Unknown Gemini tier: {tier!r}")


def api_key(tier: Tier = "paid") -> str:
    """Return the API key for `tier` (`paid` by default, or `free`), or raise DataError."""
    env_var, keychain_env, default_item = _tier_spec(tier)
    key = os.environ.get(env_var, "").strip()
    if key:
        return key
    if sys.platform != "darwin":
        raise DataError(f"Set {env_var} in your terminal; see the Gemini setup in the README")

    item = os.environ.get(keychain_env, default_item)
    try:
        found = subprocess.run(
            ["security", "find-generic-password", "-s", item, "-w"],
            capture_output=True,
            text=True,
            check=True,
        )
    except (OSError, subprocess.CalledProcessError) as error:
        raise DataError(
            f"No Keychain item {item!r}; set {keychain_env} to its name or run"
            " scripts/setup-gemini-keys.sh"
        ) from error
    return found.stdout.strip()


def optional_api_key(tier: Tier) -> str | None:
    """Return the API key for `tier` if configured, else None."""
    try:
        return api_key(tier)
    except DataError:
        return None


def available_keys(allow_free: bool = True) -> list[tuple[Tier, str]]:
    """Configured `(tier, key)` pairs in cost-conservation order: Free tier first, then Paid."""
    free_key = optional_api_key("free") if allow_free else None
    paid_key = optional_api_key("paid")
    if free_key and paid_key and free_key == paid_key:
        print(
            "Warning: Free and Paid Gemini credentials hold the same API key; treating it as paid.",
            file=sys.stderr,
            flush=True,
        )
        return [("paid", paid_key)]
    keys: list[tuple[Tier, str]] = []
    if free_key:
        keys.append(("free", free_key))
    if paid_key:
        keys.append(("paid", paid_key))
    if keys:
        return keys
    # Raise the standard setup error when no key is available.
    api_key("paid")
    raise AssertionError("unreachable")
