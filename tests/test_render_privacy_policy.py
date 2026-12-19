"""Publisher data is inserted once, with escaping appropriate to HTML and mailto."""

import json
import unittest

from render_privacy_policy import render


class RenderPrivacyPolicyTest(unittest.TestCase):
    def test_publisher_values_are_escaped_without_recursive_substitution(self) -> None:
        config = json.dumps(
            {
                "publisher": "Example & __APP_LITTLE_STEPS__",
                "email": "privacy+apps@example.org",
                "app_names": {"little-steps": "Example <Learning>"},
            }
        )
        template = (
            "<h1>__APP_LITTLE_STEPS__</h1><p>__PRIVACY_PUBLISHER__</p>"
            '<a href="mailto:__PRIVACY_EMAIL_URI__">__PRIVACY_EMAIL__</a>'
        )
        self.assertEqual(
            render(template, config),
            "<h1>Example &lt;Learning&gt;</h1><p>Example &amp; __APP_LITTLE_STEPS__</p>"
            '<a href="mailto:privacy%2Bapps@example.org">privacy+apps@example.org</a>',
        )

    def test_android_format_and_escape_characters_in_app_names_stop_publication(self) -> None:
        for name in ("100% Fun", "Back\\slash"):
            config = json.dumps(
                {"publisher": "P", "email": "p@example.org", "app_names": {"little-steps": name}}
            )
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "valid publisher"):
                render("__APP_LITTLE_STEPS__", config)

    def test_missing_values_stop_publication(self) -> None:
        with self.assertRaisesRegex(ValueError, "valid publisher"):
            render("__PRIVACY_PUBLISHER__", "")
        config = json.dumps(
            {"publisher": "Example", "email": "privacy@example.org", "app_names": {}}
        )
        with self.assertRaisesRegex(ValueError, "No publisher value"):
            render("__APP_LITTLE_STEPS__", config)
