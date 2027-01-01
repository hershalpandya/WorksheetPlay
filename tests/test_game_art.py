"""Tests for scripts/game_art.py: Nano Banana 3 transparency, Batch API, and paid-only keying."""

import base64
import io
import json
import os
import re
import sys
import tempfile
import unittest
from email.message import Message
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import game_art  # noqa: E402
import gemini_batch  # noqa: E402
from gemini_limits import BudgetExceededError, BudgetRequiredError, LimitError  # noqa: E402


def png_bytes(mode: str, color: tuple[int, ...], inner: tuple[int, ...] | None = None) -> bytes:
    image = Image.new(mode, (32, 32), color)
    if inner is not None:
        for x in range(8, 24):
            for y in range(8, 24):
                image.putpixel((x, y), inner)
    buf = io.BytesIO()
    image.save(buf, "PNG")
    return buf.getvalue()


class GameArtCostAndTransparencyTest(unittest.TestCase):
    def test_default_model_is_nano_banana_3_with_native_transparency(self) -> None:
        self.assertEqual("gemini-nano-banana-3", game_art.DEFAULT_MODEL)
        self.assertTrue(game_art.supports_native_transparency("gemini-nano-banana-3"))
        self.assertFalse(game_art.supports_native_transparency("gemini-3.1-flash-lite-image"))

    def test_image_request_sets_transparent_background_only_on_nano_banana_3(self) -> None:
        nb3 = game_art.image_request(
            "a clay star", "1:1", transparent=True, size="1K", model="gemini-nano-banana-3"
        )
        self.assertEqual(
            {"aspectRatio": "1:1", "imageSize": "1K", "background": "TRANSPARENT"},
            nb3["generationConfig"]["imageConfig"],
        )

        lite = game_art.image_request(
            "a clay star", "1:1", transparent=True, size="1K", model="gemini-3.1-flash-lite-image"
        )
        self.assertEqual({"aspectRatio": "1:1"}, lite["generationConfig"]["imageConfig"])

    def test_sprite_preserves_native_rgba_alpha_without_destroying_white_pixels(self) -> None:
        # Pure white clay figure on a native transparent background must survive intact.
        raw = png_bytes("RGBA", (0, 0, 0, 0), inner=(255, 255, 255, 255))
        webp = game_art.sprite(raw, 64)
        out = Image.open(io.BytesIO(webp)).convert("RGBA")
        self.assertEqual((16, 16), out.size)
        self.assertEqual((255, 255, 255, 255), out.getpixel((8, 8)))

    def test_sprite_still_cuts_white_background_for_opaque_rgb_images(self) -> None:
        raw = png_bytes("RGB", (255, 255, 255), inner=(220, 120, 80))
        webp = game_art.sprite(raw, 64)
        out = Image.open(io.BytesIO(webp)).convert("RGBA")
        self.assertLessEqual(out.width, 16)
        self.assertLessEqual(out.height, 16)

    def test_batch_submit_and_collect_generate_review_assets(self) -> None:
        raw = png_bytes("RGBA", (0, 0, 0, 0), inner=(255, 210, 80, 255))
        row = {
            "key": "games/etoiles.webp",
            "response": {
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {
                                    "inlineData": {
                                        "mimeType": "image/png",
                                        "data": base64.b64encode(raw).decode(),
                                    }
                                }
                            ]
                        }
                    }
                ]
            },
        }
        items = {
            "games/etoiles.webp": game_art.card_item("three golden clay stars"),
        }
        with tempfile.TemporaryDirectory() as directory:
            review = Path(directory) / "review"
            with (
                patch.object(gemini_batch, "upload", return_value="files/art") as upload,
                patch.object(gemini_batch, "submit", return_value="batches/art") as submit,
            ):
                game_art.batch_submit(
                    items,
                    review,
                    "paid-key",
                    model="gemini-nano-banana-3",
                    max_budget_usd=1.0,
                )
            rows = list(upload.call_args.args[2])
            self.assertEqual(["games/etoiles.webp"], [entry["key"] for entry in rows])
            self.assertEqual(
                "TRANSPARENT",
                rows[0]["request"]["generationConfig"]["imageConfig"]["background"],
            )
            self.assertEqual("gemini-nano-banana-3", submit.call_args.args[1])

            # Resubmitting into the same folder is refused.
            with self.assertRaises(game_art.ArtError):
                game_art.batch_submit(
                    items,
                    review,
                    "paid-key",
                    model="gemini-nano-banana-3",
                    max_budget_usd=1.0,
                )

            display = json.loads((review / "batch.json").read_text())["display"]
            done = {"done": True, "metadata": {"displayName": display, "state": "SUCCEEDED"}}
            with (
                patch.object(gemini_batch, "status", return_value=done),
                patch.object(gemini_batch, "results", return_value=[row]),
            ):
                game_art.batch_collect(review, "paid-key")

            self.assertTrue((review / "games/etoiles.webp").is_file())
            log = json.loads((review / "review.json").read_text())
            self.assertEqual("gemini-nano-banana-3", log["games/etoiles.webp"]["model"])

    def test_look_items_use_2k_opaque_for_backdrop_and_1k_transparent_for_sprites(self) -> None:
        items = game_art.look_items("argile", ["backdrop", "star"], model="gemini-nano-banana-3")
        self.assertEqual("2K", items["argile/backdrop.webp"]["imageSize"])
        self.assertFalse(items["argile/backdrop.webp"]["transparent"])
        self.assertEqual("1K", items["argile/star.webp"]["imageSize"])
        self.assertTrue(items["argile/star.webp"]["transparent"])

    def test_items_from_spec_rejects_traversal_and_non_webp_paths(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            for bad in ("../escape.webp", "/tmp/abs.webp", "games/no-ext.png"):
                spec = Path(directory) / "spec.json"
                spec.write_text(json.dumps({bad: "a clay star"}))
                with self.assertRaisesRegex(game_art.ArtError, "safe relative .webp"):
                    game_art.items_from_spec(spec)
            good = Path(directory) / "good.json"
            good.write_text(json.dumps({"games/star.webp": "a clay star"}))
            items = game_art.items_from_spec(good, model="gemini-nano-banana-3")
            self.assertEqual(["games/star.webp"], list(items))

    def test_batch_collect_saves_valid_images_when_another_row_is_corrupt(self) -> None:
        good_raw = png_bytes("RGBA", (0, 0, 0, 0), inner=(255, 210, 80, 255))
        rows = [
            {
                "key": "games/bad.webp",
                "response": {
                    "candidates": [
                        {
                            "content": {
                                "parts": [
                                    {
                                        "inlineData": {
                                            "mimeType": "image/png",
                                            "data": base64.b64encode(b"not-a-png").decode(),
                                        }
                                    }
                                ]
                            }
                        }
                    ]
                },
            },
            {
                "key": "games/good.webp",
                "response": {
                    "candidates": [
                        {
                            "content": {
                                "parts": [
                                    {
                                        "inlineData": {
                                            "mimeType": "image/png",
                                            "data": base64.b64encode(good_raw).decode(),
                                        }
                                    }
                                ]
                            }
                        }
                    ]
                },
            },
        ]
        items = {
            "games/bad.webp": game_art.card_item("bad"),
            "games/good.webp": game_art.card_item("good"),
        }
        with tempfile.TemporaryDirectory() as directory:
            review = Path(directory) / "review"
            with (
                patch.object(gemini_batch, "upload", return_value="files/art"),
                patch.object(gemini_batch, "submit", return_value="batches/art"),
            ):
                game_art.batch_submit(
                    items,
                    review,
                    "paid-key",
                    model="gemini-nano-banana-3",
                    max_budget_usd=1.0,
                )
            display = json.loads((review / "batch.json").read_text())["display"]
            done = {"done": True, "metadata": {"displayName": display, "state": "SUCCEEDED"}}
            with (
                patch.object(gemini_batch, "status", return_value=done),
                patch.object(gemini_batch, "results", return_value=rows),
                self.assertRaisesRegex(game_art.ArtError, "games/bad.webp"),
            ):
                game_art.batch_collect(review, "paid-key")
            self.assertTrue((review / "games/good.webp").is_file())
            self.assertFalse((review / "games/bad.webp").exists())

    def test_paid_image_calls_require_and_enforce_max_budget(self) -> None:
        items = {"games/etoiles.webp": game_art.card_item("stars")}
        with tempfile.TemporaryDirectory() as directory:
            review = Path(directory) / "review"
            with patch.dict(os.environ, {}, clear=False):
                os.environ.pop("GEMINI_MAX_BUDGET_USD", None)
                with (
                    patch.object(gemini_batch, "upload") as upload,
                    self.assertRaises(BudgetRequiredError),
                ):
                    game_art.batch_submit(items, review, "paid-key", model="gemini-nano-banana-3")
                upload.assert_not_called()

                with (
                    patch.object(game_art, "draw") as draw,
                    self.assertRaises(BudgetRequiredError),
                ):
                    game_art.card("etoiles", "stars", review, "paid-key")
                draw.assert_not_called()

            with self.assertRaises(BudgetExceededError):
                game_art.batch_submit(
                    items,
                    review,
                    "paid-key",
                    model="gemini-nano-banana-3",
                    max_budget_usd=0.01,
                )

    def test_draw_stops_immediately_without_sleeping_on_daily_429(self) -> None:
        rpd_error = HTTPError(
            "https://example.invalid",
            429,
            "Too Many Requests",
            Message(),
            io.BytesIO(
                json.dumps(
                    {
                        "error": {
                            "message": "Quota exceeded for RequestsPerDay.",
                            "details": [
                                {"violations": [{"quotaId": "GenerateRequestsPerDayPerProject"}]}
                            ],
                        }
                    }
                ).encode()
            ),
        )
        with (
            patch.object(game_art, "pace_request"),
            patch.object(game_art, "mark_spent") as mark_spent,
            patch.object(game_art, "urlopen", side_effect=rpd_error),
            patch("game_art.time.sleep") as sleep,
            self.assertRaisesRegex(LimitError, "daily RPD/TPD quota exhausted"),
        ):
            game_art.draw("a clay star", "paid-key", "1:1", model="gemini-nano-banana-3")
        mark_spent.assert_called_once_with("gemini-nano-banana-3", tier="paid")
        sleep.assert_not_called()


class ApproveAndCardValidationTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.review = root / "review"
        self.review.mkdir()
        self.art = root / "app/src/main/assets/art"
        self.art.mkdir(parents=True)
        self.manifest = self.art / "manifest.json"

    def write_log(self, entries: dict[str, object]) -> None:
        (self.review / "review.json").write_text(json.dumps(entries), encoding="utf-8")

    def approve(self, paths: list[str]) -> None:
        with (
            patch.object(game_art, "ART", self.art),
            patch.object(game_art, "MANIFEST", self.manifest),
        ):
            game_art.approve(self.review, paths)

    def test_approve_copies_a_safe_picture_and_records_it(self) -> None:
        (self.review / "games").mkdir()
        (self.review / "games/mon-jeu.webp").write_bytes(b"picture")
        self.write_log({"games/mon-jeu.webp": {"prompt": "p", "model": "m"}})
        self.approve([])
        self.assertEqual(b"picture", (self.art / "games/mon-jeu.webp").read_bytes())
        self.assertIn("games/mon-jeu.webp", json.loads(self.manifest.read_text(encoding="utf-8")))

    def test_approve_rejects_traversal_and_absolute_picture_paths(self) -> None:
        for bad in ("../escape.webp", "games/../../escape.webp", "/tmp/escape.webp"):
            with self.subTest(bad=bad):
                self.write_log({bad: {"prompt": "p", "model": "m"}})
                with self.assertRaises(game_art.ArtError):
                    self.approve([bad])
        self.assertFalse((self.art.parent / "escape.webp").exists())

    def test_approve_rejects_traversal_and_absolute_program_paths(self) -> None:
        (self.review / "games").mkdir()
        (self.review / "games/mon-jeu.webp").write_bytes(b"picture")
        for bad in ("../evil.py", "/tmp/evil.py", "a/../../evil.py"):
            with self.subTest(bad=bad):
                self.write_log({"games/mon-jeu.webp": {"program": bad, "programSha256": "x"}})
                with self.assertRaises(game_art.ArtError):
                    self.approve([])
        self.assertFalse((self.art.parent.parent / "evil.py").exists())

    def test_approve_rejects_a_symlink_that_escapes_the_art_root(self) -> None:
        outside = self.art.parent / "outside"
        outside.mkdir()
        (self.art / "games").symlink_to(outside)
        (self.review / "games").mkdir()
        (self.review / "games/mon-jeu.webp").write_bytes(b"picture")
        self.write_log({"games/mon-jeu.webp": {"prompt": "p", "model": "m"}})
        with self.assertRaises(game_art.ArtError):
            self.approve([])
        self.assertEqual([], list(outside.iterdir()))

    def test_card_rejects_unsafe_game_ids(self) -> None:
        for bad in ("../x", "a/b", "", "UPPER", "a b", "-x", "x.webp", "x/../y"):
            with self.subTest(bad=bad), patch.object(game_art, "_generate_items") as generate:
                with self.assertRaises(game_art.ArtError):
                    game_art.card(bad, "a star", self.review, "key")
                generate.assert_not_called()

    def test_card_accepts_a_real_game_id(self) -> None:
        with patch.object(game_art, "_generate_items") as generate:
            game_art.card("compter-les-etoiles", "a star", self.review, "key")
        self.assertEqual(["games/compter-les-etoiles.webp"], list(generate.call_args.args[0]))

    def test_main_reports_a_bad_rpm_instead_of_a_traceback(self) -> None:
        argv = ["game_art.py", "look", "argile", "--out", str(self.review), "--rpm", "0"]
        with patch.object(sys, "argv", argv), patch("sys.stderr", new_callable=io.StringIO) as err:
            self.assertEqual(1, game_art.main())
        self.assertIn("--rpm", err.getvalue())

    def test_avatar_items_define_twelve_transparent_square_clay_avatars(self) -> None:
        expected = [
            "fox",
            "owl",
            "cat",
            "panda",
            "frog",
            "bunny",
            "penguin",
            "lion",
            "dino",
            "unicorn",
            "rocket",
            "starfish",
        ]
        self.assertEqual(expected, list(game_art.AVATAR_PICTURES))
        items = game_art.avatar_items(expected, model="gemini-nano-banana-3")
        self.assertEqual([f"avatars/{name}.webp" for name in expected], list(items))
        fox = items["avatars/fox.webp"]
        self.assertEqual("1:1", fox["aspect"])
        self.assertEqual("avatar", fox["kind"])
        self.assertEqual(512, fox["size"])
        self.assertTrue(fox["transparent"])
        self.assertEqual("1K", fox["imageSize"])
        self.assertIn("pâte à modeler", fox["prompt"])
        self.assertIn("transparent background", fox["prompt"])

    def test_main_parses_avatars_and_batch_submit_avatars(self) -> None:
        argv = [
            "game_art.py",
            "avatars",
            "--only",
            "fox",
            "--out",
            str(self.review),
            "--max-budget-usd",
            "0.5",
        ]
        with (
            patch.object(sys, "argv", argv),
            patch.object(game_art, "api_key", return_value="paid-key"),
            patch.object(game_art, "generate_avatars") as gen,
        ):
            self.assertEqual(0, game_art.main())
        self.assertEqual(["fox"], gen.call_args.args[2])
        self.assertEqual(0.5, gen.call_args.kwargs["max_budget_usd"])

        batch_argv = [
            "game_art.py",
            "batch-submit",
            "--avatars",
            "--out",
            str(self.review),
            "--max-budget-usd",
            "0.6",
        ]
        with (
            patch.object(sys, "argv", batch_argv),
            patch.object(game_art, "api_key", return_value="paid-key"),
            patch.object(game_art, "batch_submit") as submit,
        ):
            self.assertEqual(0, game_art.main())
        self.assertEqual(12, len(submit.call_args.args[0]))
        self.assertEqual(0.6, submit.call_args.kwargs["max_budget_usd"])

    def test_clay_sprite_items_define_nine_transparent_argile_sprites(self) -> None:
        expected = [
            "basket-wicker",
            "basket-terracotta",
            "basket-mint",
            "mascot-curious",
            "mascot-proud",
            "medallion-mathematics",
            "medallion-language",
            "medallion-discovery",
            "medallion-all",
        ]
        self.assertEqual(tuple(expected), game_art.CLAY_SPRITE_NAMES)
        items = game_art.clay_sprite_items(model="gemini-nano-banana-3")
        self.assertEqual([f"argile/{name}.webp" for name in expected], list(items))
        for name in expected:
            spec = items[f"argile/{name}.webp"]
            self.assertEqual("1:1", spec["aspect"])
            self.assertEqual("sprite", spec["kind"])
            self.assertTrue(spec["transparent"])
            self.assertEqual("1K", spec["imageSize"])
            self.assertIn("pâte à modeler", spec["prompt"])
            self.assertIn("transparent background", spec["prompt"])
        self.assertEqual(384, items["argile/basket-wicker.webp"]["size"])
        self.assertEqual(384, items["argile/basket-terracotta.webp"]["size"])
        self.assertEqual(384, items["argile/basket-mint.webp"]["size"])
        self.assertEqual(640, items["argile/mascot-curious.webp"]["size"])
        self.assertEqual(640, items["argile/mascot-proud.webp"]["size"])
        self.assertEqual(256, items["argile/medallion-mathematics.webp"]["size"])
        self.assertEqual(256, items["argile/medallion-language.webp"]["size"])
        self.assertEqual(256, items["argile/medallion-discovery.webp"]["size"])
        self.assertEqual(256, items["argile/medallion-all.webp"]["size"])
        for pose in ("mascot-curious", "mascot-proud"):
            prompt = items[f"argile/{pose}.webp"]["prompt"]
            self.assertIn("coral pink spiral shell", prompt)
            self.assertIn("mint green body", prompt)
        self.assertIn("never sad", items["argile/mascot-curious.webp"]["prompt"])
        with self.assertRaisesRegex(game_art.ArtError, "Unknown clay sprite"):
            game_art.clay_sprite_item("basket-unknown")

    def test_main_parses_clay_sprites_and_batch_submit_clay_sprites(self) -> None:
        argv = [
            "game_art.py",
            "clay-sprites",
            "--only",
            "basket-wicker",
            "--out",
            str(self.review),
            "--max-budget-usd",
            "0.35",
        ]
        with (
            patch.object(sys, "argv", argv),
            patch.object(game_art, "api_key", return_value="paid-key"),
            patch.object(game_art, "generate_clay_sprites") as gen,
        ):
            self.assertEqual(0, game_art.main())
        self.assertEqual(["basket-wicker"], gen.call_args.args[2])
        self.assertEqual(0.35, gen.call_args.kwargs["max_budget_usd"])

        batch_argv = [
            "game_art.py",
            "batch-submit",
            "--clay-sprites",
            "--out",
            str(self.review),
            "--max-budget-usd",
            "0.35",
        ]
        with (
            patch.object(sys, "argv", batch_argv),
            patch.object(game_art, "api_key", return_value="paid-key"),
            patch.object(game_art, "batch_submit") as submit,
        ):
            self.assertEqual(0, game_art.main())
        self.assertEqual(9, len(submit.call_args.args[0]))
        self.assertEqual(0.35, submit.call_args.kwargs["max_budget_usd"])

    def test_keepsake_asset_items_define_21_stamps_emblems_and_backdrops(self) -> None:
        self.assertEqual(16, len(game_art.STAMP_PICTURES))
        self.assertEqual(3, len(game_art.EMBLEM_PICTURES))
        self.assertEqual(2, len(game_art.EXTRA_BACKDROPS))
        self.assertEqual(21, len(game_art.KEEPSAKE_ASSET_NAMES))
        items = game_art.keepsake_asset_items(model="gemini-nano-banana-3")
        self.assertEqual(21, len(items))
        for name in game_art.STAMP_PICTURES:
            spec = items[f"argile/stamp-{name}.webp"]
            self.assertEqual("1:1", spec["aspect"])
            self.assertEqual("sprite", spec["kind"])
            self.assertEqual(384, spec["size"])
            self.assertTrue(spec["transparent"])
            self.assertEqual("1K", spec["imageSize"])
            self.assertNotIn("{picture}", spec["prompt"])
        for name in game_art.EMBLEM_PICTURES:
            spec = items[f"argile/emblem-{name}.webp"]
            self.assertEqual("1:1", spec["aspect"])
            self.assertEqual("sprite", spec["kind"])
            self.assertEqual(384, spec["size"])
            self.assertTrue(spec["transparent"])
            self.assertEqual("1K", spec["imageSize"])
            self.assertNotIn("{picture}", spec["prompt"])
        for name in game_art.EXTRA_BACKDROPS:
            spec = items[f"argile/{name}.webp"]
            self.assertEqual("16:9", spec["aspect"])
            self.assertEqual("backdrop", spec["kind"])
            self.assertEqual(0, spec["size"])
            self.assertFalse(spec["transparent"])
            self.assertEqual("2K", spec["imageSize"])
            self.assertNotIn("{picture}", spec["prompt"])
            self.assertIn(game_art.CALM_CENTRE, spec["prompt"])
        stamps_java = (
            Path(__file__).resolve().parent.parent
            / "app/src/main/java/be/hershalpandya/appforkids/Stamps.java"
        ).read_text(encoding="utf-8")
        java_stamps = set(
            re.findall(r'"([a-z-]+)"', stamps_java.split("List.of(", 1)[1].split(");", 1)[0])
        )
        self.assertEqual(java_stamps, set(game_art.STAMP_PICTURES))
        with self.assertRaisesRegex(game_art.ArtError, "Unknown keepsake asset"):
            game_art.keepsake_asset_item("stamp-unknown")

    def test_main_parses_keepsake_assets_and_batch_submit_keepsake_assets(self) -> None:
        argv = [
            "game_art.py",
            "keepsake-assets",
            "--only",
            "stamp-counting",
            "--out",
            str(self.review),
            "--max-budget-usd",
            "0.65",
        ]
        with (
            patch.object(sys, "argv", argv),
            patch.object(game_art, "api_key", return_value="paid-key"),
            patch.object(game_art, "generate_keepsake_assets") as gen,
        ):
            self.assertEqual(0, game_art.main())
        self.assertEqual(["stamp-counting"], gen.call_args.args[2])
        self.assertEqual(0.65, gen.call_args.kwargs["max_budget_usd"])

        batch_argv = [
            "game_art.py",
            "batch-submit",
            "--keepsake-assets",
            "--out",
            str(self.review),
            "--max-budget-usd",
            "0.65",
        ]
        with (
            patch.object(sys, "argv", batch_argv),
            patch.object(game_art, "api_key", return_value="paid-key"),
            patch.object(game_art, "batch_submit") as submit,
        ):
            self.assertEqual(0, game_art.main())
        self.assertEqual(21, len(submit.call_args.args[0]))
        self.assertEqual(0.65, submit.call_args.kwargs["max_budget_usd"])


if __name__ == "__main__":
    unittest.main()
