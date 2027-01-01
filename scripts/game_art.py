#!/usr/bin/env python3
"""Draw the app's pictures with Gemini for review, approve them into the APK, or check them.

The app's one look (ADR 0009) has a Pâte à modeler backdrop, guide character and counting star.
Game cards use the same clay style. The app never calls Gemini: it shows the approved WebP files bundled in the APK.
"""

import argparse
import base64
import hashlib
import io
import json
import os
import re
import shutil
import sys
import time
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import gemini_batch
from gemini_credentials import api_key
from gemini_limits import (
    BudgetTracker,
    LimitError,
    classify_429,
    default_rpm,
    estimate_image_usd,
    mark_spent,
    record_request,
    wait_for_slot,
)
from jsonio import DataError, read_json

REPO = Path(__file__).resolve().parents[1]
ART = REPO / "app/src/main/assets/art"
MANIFEST = ART / "manifest.json"
DEFAULT_MODEL = "gemini-nano-banana-3"
MODEL = os.environ.get("GEMINI_IMAGE_MODEL", DEFAULT_MODEL)
# Nano Banana 3 costs $0.0336 live / $0.0168 Batch at 1K (14 December 2026) and supports native
# transparent backgrounds; GEMINI_IMAGE_SIZE overrides the size (e.g. "512" on 3.1 Flash Image).
IMAGE_SIZE = os.environ.get("GEMINI_IMAGE_SIZE", "")
ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
RETRIES = 5
# Requests run at --rpm, or at 60% of the model's stored limit (gemini_limits.py), and count
# against its Paid Tier daily budget (Nano Banana image models do not support the Free tier).
rpm_override: float | None = None
next_start = 0.0


def supports_native_transparency(model: str) -> bool:
    """Whether `model` supports native RGBA transparency (`imageConfig.background=TRANSPARENT`)."""
    return model == "gemini-nano-banana-3"


def set_rpm(rpm: float) -> None:
    """Pace requests at rpm a minute instead of the stored default, retries counted."""
    global rpm_override
    if rpm <= 0:
        raise ArtError("--rpm must be a positive number of requests per minute")
    rpm_override = rpm


BACKDROP_SIZE = (2000, 1200)
SPRITE_SIZES = {
    "mascot": 640,
    "mascot-cheer": 640,
    "mascot-curious": 640,
    "mascot-proud": 640,
    "basket": 384,
    "medallion": 256,
    "stamp": 384,
    "emblem": 384,
    "star": 256,
    "card": 560,
    "planet": 640,
    "diagram": 1600,
    "avatar": 512,
}

ON_WHITE = (
    " Full figure, centred, with generous margin, on a plain solid pure white background."
    " No ground shadow, no text, no letters, no frame."
)
ON_TRANSPARENT = (
    " Full figure, centred, with generous margin, on a transparent background."
    " No ground shadow, no text, no letters, no frame."
)
CALM_CENTRE = (
    " Landscape 16:9. Keep the large central area and the upper middle calm and nearly empty:"
    " decoration only along the bottom edge and in the corners. No characters, no text, no letters."
)
# Shared by every look's counting star: simple, countable, without a face (Petersen & McNeil).
STAR = (
    "A single five-pointed star, a simple countable object for a counting game, bright sunny"
    " lemon-gold yellow (not brown, not orange) with a slightly darker golden outline and one"
    " small white highlight, no face, no sparkles, nothing around it."
)
CARD = (
    "A picture for a children's learning game card: {picture}. Soft 3D pâte à modeler"
    " illustration, handmade matte modelling clay with softly rounded forms and only a few subtle"
    " fingerprints, gentle studio light, warm pastel peach, mint, butter yellow and lavender."
    " Simple, clear shapes recognisable to a six-year-old. No dark outline, no printed marks,"
    " no text, no letters, no numerals, no motion lines."
)

# Solar-system pictures keep each body's real colours, so the games' facts hold (#96).
PLANET = (
    "A picture for a children's science game: {picture}. Soft 3D pâte à modeler illustration,"
    " handmade matte modelling clay with softly rounded forms and a few subtle fingerprints,"
    " gentle studio light. Keep the body's true colours so a six-year-old recognises it."
    " Simple, clear shapes. No face, no text, no letters, no numerals, no motion lines."
)
PLANET_PICTURES = {
    "soleil": "the Sun, a big glowing yellow-orange ball of clay with a few soft flame bumps",
    "mercure": "the planet Mercury, a small grey ball of clay covered with little round craters",
    "venus": "the planet Venus, a pale creamy yellow ball of clay wrapped in thick swirling clouds",
    "terre": (
        "the planet Earth, a ball of clay with blue oceans, green and brown continents and a"
        " few white clouds"
    ),
    "mars": "the planet Mars, a rusty red ball of clay with a few small craters",
    "jupiter": (
        "the planet Jupiter, a big ball of clay with cream, orange and brown stripes and one"
        " oval red spot"
    ),
    "saturne": (
        "the planet Saturn, a pale golden ball of clay with large flat rings around it, seen"
        " slightly from above, the whole ring visible and floating, nothing under it"
    ),
    "uranus": (
        "the planet Uranus, a smooth pale blue-green ball of clay with soft faint bands, no rings"
    ),
    "neptune": "the planet Neptune, a deep blue ball of clay with a few white streaks",
}
SOLAR_SYSTEM = (
    "the solar system in a row from left to right: on the far left a big glowing yellow Sun,"
    " then exactly eight planets in this order, each clearly separated: tiny grey Mercury with"
    " craters, small pale yellow cloudy Venus, small blue and green Earth with white clouds,"
    " small red Mars, then the largest planet Jupiter with orange and cream stripes and a red"
    " spot, then golden Saturn with large flat rings, then medium blue-green Uranus tipped on"
    " its side with thin vertical rings, then medium deep blue Neptune last. Jupiter is the"
    " biggest planet; Mercury is the smallest. Landscape 16:9"
)

LOOKS: dict[str, dict[str, str]] = {
    "argile": {
        "style": (
            "Soft 3D pâte à modeler illustration, matte modelling clay, softly rounded shapes,"
            " subtle fingerprints, gentle studio lighting, pastel peach, mint, butter yellow and"
            " lavender."
        ),
        "mascot": (
            "a cute snail made of modelling clay, a coral pink spiral shell and a mint green body,"
            " eyes on two little stalks, a gentle smile"
        ),
        "backdrop": (
            "A soft peach background with gentle pastel clay blobs: mint mounds and small pebbles"
            " along the bottom, a butter-yellow sun blob in the top right, a lavender blob at left."
        ),
    },
}
ASSETS = ("backdrop", "mascot", "mascot-cheer", "star")
AVATAR = (
    "A cute children's profile avatar of {picture}. Soft 3D pâte à modeler illustration,"
    " handmade matte modelling clay with softly rounded plump shapes and subtle fingerprints,"
    " gentle studio lighting, warm pastel palette (peach, mint, butter yellow, lavender, sky"
    " blue, coral). Friendly smiling face, centred character portrait recognisable at small"
    " icon size to a six-year-old. No dark outline, no text, no letters, no numerals, no frame."
)
AVATAR_PICTURES: dict[str, str] = {
    "fox": "a cheerful little orange clay fox with cream cheeks and fluffy ears",
    "owl": "a friendly round lavender-and-cream clay owl with big warm eyes",
    "cat": "a happy peach-striped clay kitten with tiny whiskers and a pink nose",
    "panda": "a chubby smiling clay panda with soft charcoal ears and rosy cheeks",
    "frog": "a cheerful mint-green clay frog with big gentle eyes and a wide smile",
    "bunny": "a sweet cream clay bunny with floppy pastel-pink ears",
    "penguin": "a plump clay baby penguin with a soft blue-grey coat and butter-yellow beak",
    "lion": "a friendly little golden clay lion cub with a fluffy coral-orange mane",
    "dino": "a cute baby mint-and-butter-yellow clay dinosaur with tiny rounded back plates",
    "unicorn": "a gentle pastel clay unicorn with a soft lavender mane and golden horn",
    "rocket": (
        "a playful plump clay space rocket in coral red and cream with a tiny smiling round"
        " porthole window, smooth rounded side fins, and a single small butter-yellow teardrop"
        " flame underneath (no legs, no feet, no smoke clouds)"
    ),
    "starfish": "a happy pastel-peach clay starfish with rounded arms and a gentle smile",
}
BASKET_PROMPT = (
    "A single cosy handmade sorting basket for a children's learning game: {picture}."
    " Soft 3D pâte à modeler illustration, matte modelling clay with softly rounded plump"
    " shapes and subtle fingerprints, gentle studio lighting, warm pastel palette."
    " Slightly elevated front view showing the open top and empty inside clearly."
    " Simple, sturdy shape. No dark outline, no items inside, no text, no letters, no numerals."
)
BASKET_PICTURES: dict[str, str] = {
    "wicker": "a warm honey-wicker woven clay basket with a rounded braided rim and open top",
    "terracotta": "a warm soft terracotta-peach clay basket with a rounded rim and open top",
    "mint": "a soft pastel mint-green clay basket with a rounded rim and open top",
}
MASCOT_EXTRA_POSES: dict[str, str] = {
    "curious": (
        "with a gentle head-tilt, curious encouraging expression, bright friendly eyes on its"
        " stalks, and a soft warm smile (never sad, never frowning, never scolding)"
    ),
    "proud": (
        "in a happy proud completion pose, beaming warmly with bright delighted eyes and a"
        " cosy celebratory posture"
    ),
}
MEDALLION_PROMPT = (
    "A miniature iconic object for a children's subject badge: {picture}."
    " Soft 3D pâte à modeler illustration, handmade matte modelling clay with softly rounded"
    " plump shapes and subtle fingerprints, gentle studio lighting, warm pastel palette"
    " (peach, mint, butter yellow, lavender, sky blue, coral)."
    " Clear, bold silhouette recognisable at small icon size to a six-year-old."
    " No dark outline, no background disc or badge border, no text, no letters, no numerals."
)
MEDALLION_PICTURES: dict[str, str] = {
    "mathematics": (
        "a small colourful pastel clay abacus with round butter-yellow, coral and mint counting"
        " beads on three neat horizontal bars"
    ),
    "language": (
        "an open pastel clay storybook with smooth blank cream pages beside a cute chunky"
        " butter-yellow clay pencil"
    ),
    "discovery": (
        "a cute pastel sky-blue clay magnifying glass beside a tiny fresh mint-green clay sprout"
        " with two rounded leaves"
    ),
    "all": (
        "a cheerful pastel clay rainbow arch in peach, butter yellow, mint and lavender"
        " cradling one small sunny golden clay star"
    ),
}
CLAY_SPRITE_NAMES: tuple[str, ...] = (
    *(f"basket-{name}" for name in BASKET_PICTURES),
    *(f"mascot-{name}" for name in MASCOT_EXTRA_POSES),
    *(f"medallion-{name}" for name in MEDALLION_PICTURES),
)
STAMP_PROMPT = (
    "A charming miniature handmade clay keepsake stamp for a children's discovery notebook:"
    " {picture}. Soft 3D pâte à modeler illustration, matte modelling clay with softly rounded"
    " plump shapes and subtle fingerprints, gentle studio lighting, warm pastel palette"
    " (peach, mint, butter yellow, lavender, sky blue, coral). Clear bold silhouette readable"
    " at 96 dp icon size. No dark outline, no background frame or disc, no text, no letters,"
    " no numerals."
)
STAMP_PICTURES: dict[str, str] = {
    "counting": (
        "three sunny golden clay stars lined up neatly on a tiny curved pastel mint clay ribbon"
    ),
    "numbers": (
        "a small colourful pastel clay abacus frame with round coral, butter-yellow and mint"
        " counting beads"
    ),
    "addition": (
        "a cosy pastel clay balance scale holding tiny peach and mint clay marbles evenly on"
        " both pans"
    ),
    "multiplication": (
        "a neat three-by-three tray of plump pastel butter-yellow and peach clay tiles arranged"
        " in rows"
    ),
    "fractions": (
        "a cheerful round pastel clay pie cut into four equal slices with one slice gently lifted"
    ),
    "time": (
        "a friendly round pastel cream clay clock face with two soft coral hands and tiny mint"
        " dots around the rim, no numerals"
    ),
    "mathematics": (
        "a miniature pastel coral clay ruler crossed gently with a cute butter-yellow clay compass"
    ),
    "sounds-letters": (
        "a cute pastel sky-blue clay megaphone beside two puffy peach and butter-yellow clay"
        " speech clouds"
    ),
    "syllables": (
        "three chunky rounded pastel clay building blocks in peach, mint and lavender linked"
        " together like a tiny train"
    ),
    "synonyms": (
        "two happy twin rounded clay speech bubbles, one peach and one mint, with a tiny coral"
        " heart between them"
    ),
    "conjugation": (
        "a cute chunky pastel lavender clay fountain pen tracing a smooth swirling golden clay"
        " ribbon"
    ),
    "singular-plural": (
        "one plump coral clay apple on the left beside a cosy trio of three small mint clay"
        " apples on the right"
    ),
    "masculine-feminine": (
        "two friendly miniature clay hats side by side, a soft sky-blue cap and a pastel"
        " lavender sunhat with a tiny flower"
    ),
    "language": (
        "an open pastel clay storybook with smooth blank cream pages and a tiny sunny golden"
        " clay star rising above it"
    ),
    "solar-system": (
        "a miniature golden clay ringed planet orbiting beside a tiny cheerful pastel yellow"
        " clay sun"
    ),
    "discovery": (
        "a pastel sky-blue clay magnifying glass beside a fresh mint-green clay sprout with"
        " two rounded leaves"
    ),
}
EMBLEM_PROMPT = (
    "A gentle handmade clay decorative emblem for a children's learning app: {picture}."
    " Soft 3D pâte à modeler illustration, matte modelling clay with softly rounded plump"
    " shapes and subtle fingerprints, gentle studio lighting, warm pastel palette (peach, mint,"
    " butter yellow, lavender, terracotta). No dark outline, no text, no letters, no numerals."
)
EMBLEM_PICTURES: dict[str, str] = {
    "finish-flower": (
        "a cheerful little handmade clay daisy flower with soft coral-peach petals and a"
        " butter-yellow centre on a short mint clay stem with two tiny leaves"
    ),
    "wreath": (
        "a calm circular handmade clay laurel wreath of soft pastel mint-green leaves dotted"
        " with tiny butter-yellow clay berries, open and empty in the middle"
    ),
    "ribbon": (
        "a cosy vertical handmade pastel terracotta-coral clay bookmark ribbon with a softly"
        " notched bottom tail and one small sunny golden clay star near the top"
    ),
}
EXTRA_BACKDROPS: dict[str, str] = {
    "backdrop-studio": (
        "A serene, grown-up ultra-calm handmade matte clay craft studio desk in soft warm"
        " linen-cream. Keep the entire central area and upper middle completely plain, calm,"
        " and uncluttered. Place only minimal, tasteful geometric matte clay stationery shapes"
        " (a muted sage-mint pebble tray, a soft terracotta clay coaster, a pale slate-blue"
        " rounded eraser block) tucked quietly into the bottom-left and bottom-right corners."
        " No preschool hills, no faces, no characters, no text, no letters, no numerals."
    ),
    "backdrop-carnet": (
        "A warm cream-ivory handmade paper keepsake notebook spread seen softly from above,"
        " framed only along the outer edges by soft rounded matte pastel peach and mint clay"
        " notebook corners and a subtle stitched clay binding trim along the very edges. Keep"
        " the entire large central area completely plain, smooth, light warm cream paper with"
        " zero lines, zero grid, zero text, zero letters, zero characters."
    ),
}
KEEPSAKE_ASSET_NAMES: tuple[str, ...] = (
    *(f"stamp-{name}" for name in STAMP_PICTURES),
    *(f"emblem-{name}" for name in EMBLEM_PICTURES),
    *EXTRA_BACKDROPS,
)
GAME_CARD_PICTURES = {
    "compter-les-etoiles": "three friendly golden clay stars in a row, ready to be counted",
    "ecrire-et-decouper-les-fractions": (
        "child-safe scissors beside a square clay-coloured paper sheet divided into equal pieces"
    ),
    "l-atelier-des-fractions": (
        "a round clay birthday cake cut into eight equal slices with pink frosting, and a small"
        " rounded cake knife beside it"
    ),
    "les-fractions-autour-de-moi": (
        "a sandwich cut in half, a pizza cut into equal slices and an orange split into segments,"
        " on a small picnic cloth"
    ),
    "les-planetes": "a smiling clay rocket flying past a blue and green Earth and a red Mars",
    "les-syllabes-des-planetes": (
        "a ringed golden clay planet beside three rounded clay building blocks in a row,"
        " floating, with no table or ground under them"
    ),
    "qui-suis-je-dans-le-systeme-solaire": (
        "a child's clay magnifying glass held in front of a red planet and a ringed planet"
    ),
    "les-mots-de-meme-sens": (
        "two friendly round clay speech bubbles of the same shape, one mint and one peach,"
        " high-fiving like twins, with a small coral heart between them"
    ),
    "partager-et-comparer-les-parts": (
        "two happy children sharing chocolate broken into equal clay squares"
    ),
}


class ArtError(Exception):
    pass


def sprite_suffix(model: str | None = None) -> str:
    return ON_TRANSPARENT if supports_native_transparency(model or MODEL) else ON_WHITE


def prompt_for(look: str, asset: str, model: str | None = None) -> str:
    spec = LOOKS[look]
    if asset == "backdrop":
        return f"{spec['style']} {spec['backdrop']}{CALM_CENTRE}"
    style = spec.get("sprite_style", spec["style"])
    suffix = sprite_suffix(model)
    if asset == "mascot":
        return f"{style} {spec['mascot']}, standing, calm and happy.{suffix}"
    if asset == "mascot-cheer":
        return f"{style} {spec['mascot']}, cheering with both arms up, delighted.{suffix}"
    if asset == "star":
        return f"{style} {STAR}{suffix}"
    raise ArtError(f"Unknown asset {asset!r}; choose from {', '.join(ASSETS)}")


def image_request(
    prompt: str,
    aspect: str,
    *,
    transparent: bool = False,
    size: str = "1K",
    model: str | None = None,
) -> dict[str, Any]:
    """Build a GenerateContentRequest for live or Batch image generation."""
    active_model = model or MODEL
    image_config: dict[str, str] = {"aspectRatio": aspect}
    if supports_native_transparency(active_model):
        image_config["imageSize"] = IMAGE_SIZE or size
        image_config["background"] = "TRANSPARENT" if transparent else "OPAQUE"
    elif IMAGE_SIZE:
        image_config["imageSize"] = IMAGE_SIZE
    return {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "responseModalities": ["IMAGE"],
            "imageConfig": image_config,
        },
    }


def _extract_image_bytes(result: dict[str, Any]) -> bytes:
    try:
        return next(
            base64.b64decode(part["inlineData"]["data"])
            for part in result["candidates"][0]["content"]["parts"]
            if "inlineData" in part
        )
    except (StopIteration, KeyError, IndexError, TypeError, ValueError) as error:
        raise ArtError("Gemini did not return a picture; try again or reword it") from error


def pace_request(model: str | None = None) -> None:
    """Keep image generation at its Paid Tier pace and daily budget."""
    global next_start
    active = model or MODEL
    rpm = rpm_override if rpm_override is not None else default_rpm(active, tier="paid")
    next_start = wait_for_slot(active, 60 / rpm, next_start, tier="paid")
    record_request(active, tier="paid")


def draw(
    prompt: str,
    key: str,
    aspect: str,
    *,
    transparent: bool = False,
    size: str = "1K",
    model: str | None = None,
) -> bytes:
    """Return Gemini's image for the prompt."""
    active = model or MODEL
    body = image_request(prompt, aspect, transparent=transparent, size=size, model=active)
    request = Request(
        ENDPOINT.format(model=active),
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", "x-goog-api-key": key},
    )
    for attempt in range(RETRIES):
        pace_request(active)
        try:
            with urlopen(request, timeout=300) as response:
                result: dict[str, Any] = json.load(response)
            break
        except HTTPError as error:
            if error.code == 429:
                info = classify_429(error)
                if info.is_daily_or_exhausted:
                    mark_spent(active, tier="paid")
                    raise LimitError(f"paid tier {active}: {info.summary}") from error
                if attempt == RETRIES - 1:
                    raise ArtError(info.summary) from error
                print(info.summary, file=sys.stderr, flush=True)
                time.sleep(info.retry_seconds)
                continue
            if error.code not in (500, 503) or attempt == RETRIES - 1:
                raise ArtError(f"Gemini returned HTTP {error.code}") from error
            print("Gemini is busy: waiting a minute", file=sys.stderr, flush=True)
            time.sleep(65)
        except URLError as error:
            raise ArtError("Could not reach Gemini") from error
    return _extract_image_bytes(result)


def backdrop(raw: bytes) -> bytes:
    """Cover the tablet screen: scale to fill 2000×1200, then crop the middle."""
    from PIL import Image  # Only for drawing; `check` runs on the build machine's python3.

    picture = Image.open(io.BytesIO(raw)).convert("RGB")
    width, height = BACKDROP_SIZE
    scale = max(width / picture.width, height / picture.height)
    picture = picture.resize(
        (round(picture.width * scale), round(picture.height * scale)), Image.Resampling.LANCZOS
    )
    left = (picture.width - width) // 2
    top = (picture.height - height) // 2
    picture = picture.crop((left, top, left + width, top + height))
    out = io.BytesIO()
    picture.save(out, "WEBP", quality=80, method=6)
    return out.getvalue()


def sprite(raw: bytes, size: int) -> bytes:
    """Trim a transparent sprite (or cut it out of a white background) and fit it in a size×size box."""
    from PIL import Image, ImageDraw, ImageFilter

    source = Image.open(io.BytesIO(raw))
    has_alpha = source.mode in ("RGBA", "LA") or "transparency" in source.info
    if has_alpha:
        rgba = source.convert("RGBA")
        alpha_band = rgba.getchannel("A")
        extrema = alpha_band.getextrema()
        if isinstance(extrema, tuple) and isinstance(extrema[0], (int, float)) and extrema[0] < 250:
            box = alpha_band.point(lambda value: 255 if value > 16 else 0).getbbox()
            if box is None:
                raise ArtError("The transparent picture is empty; draw it again")
            figure = rgba.crop(box)
            figure.thumbnail((size, size), Image.Resampling.LANCZOS)
            out = io.BytesIO()
            figure.save(out, "WEBP", quality=88, method=6)
            return out.getvalue()

    picture = source.convert("RGB")
    marked = picture.copy()
    sentinel = (255, 0, 254)
    width, height = marked.size
    step = max(1, min(width, height) // 32)
    edge = [(x, y) for x in range(0, width, step) for y in (0, height - 1)]
    edge += [(x, y) for y in range(0, height, step) for x in (0, width - 1)]
    for point in edge:
        pixel = marked.getpixel(point)
        if isinstance(pixel, tuple) and pixel != sentinel and min(pixel[:3]) >= 225:
            ImageDraw.floodfill(marked, point, sentinel, thresh=40)
    alpha = Image.new("L", marked.size, 255)
    alpha.putdata([0 if pixel == sentinel else 255 for pixel in marked.get_flattened_data()])
    # Drop the pale fringe the cut leaves, then soften the edge slightly.
    alpha = alpha.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(0.8))
    figure = picture.convert("RGBA")
    figure.putalpha(alpha)
    box = alpha.point(lambda value: 255 if value > 16 else 0).getbbox()
    if box is None:
        raise ArtError("The picture has no figure on a white background; draw it again")
    figure = figure.crop(box)
    figure.thumbnail((size, size), Image.Resampling.LANCZOS)
    out = io.BytesIO()
    figure.save(out, "WEBP", quality=88, method=6)
    return out.getvalue()


def _validate_output_path(path: str, root: Path | None = None) -> None:
    """Reject empty, absolute, non-WebP, or path-traversing relative art paths."""
    candidate = Path(path)
    if (
        not path
        or candidate.is_absolute()
        or ".." in candidate.parts
        or candidate.suffix.lower() != ".webp"
    ):
        raise ArtError(f"{path!r}: expected a safe relative .webp path")
    if root is not None:
        resolved_root = root.resolve()
        if not (resolved_root / candidate).resolve().is_relative_to(resolved_root):
            raise ArtError(f"{path!r}: path escapes {root}")


GAME_ID = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")


def _validate_game_id(game: str) -> None:
    """Reject anything but a lowercase-hyphenated game ID, so it cannot reshape a path."""
    if not GAME_ID.fullmatch(game):
        raise ArtError(f"{game!r}: expected a game ID such as compter-les-etoiles")


def _safe_join(root: Path, relative: str) -> Path:
    """`root / relative`, refusing absolute, `..` and symlink-escaping paths."""
    candidate = Path(relative)
    if not relative or candidate.is_absolute() or ".." in candidate.parts:
        raise ArtError(f"{relative!r}: expected a safe relative path")
    resolved_root = root.resolve()
    joined = root / candidate
    if not joined.resolve().is_relative_to(resolved_root):
        raise ArtError(f"{relative!r}: path escapes {root}")
    return joined


def save_for_review(
    review: Path, path: str, picture: bytes, prompt: str, model: str | None = None
) -> None:
    _validate_output_path(path, review)
    target = review / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(picture)
    log = review / "review.json"
    entries: dict[str, Any] = {}
    if log.exists():
        loaded = read_json(log)
        if not isinstance(loaded, dict):
            raise ArtError(f"{log}: expected a JSON object")
        entries = loaded
    entries[path] = {"prompt": prompt, "model": model or MODEL}
    log.write_text(json.dumps(entries, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{target}\n  {prompt}")


def card_item(picture: str, model: str | None = None) -> dict[str, Any]:
    return {
        "prompt": CARD.format(picture=picture) + sprite_suffix(model),
        "aspect": "1:1",
        "kind": "sprite",
        "size": SPRITE_SIZES["card"],
        "transparent": True,
        "imageSize": "1K",
    }


def avatar_item(picture: str, model: str | None = None) -> dict[str, Any]:
    return {
        "prompt": AVATAR.format(picture=picture) + sprite_suffix(model),
        "aspect": "1:1",
        "kind": "avatar",
        "size": SPRITE_SIZES["avatar"],
        "transparent": True,
        "imageSize": "1K",
    }


def avatar_items(names: list[str], model: str | None = None) -> dict[str, dict[str, Any]]:
    return {f"avatars/{name}.webp": avatar_item(AVATAR_PICTURES[name], model) for name in names}


def clay_sprite_item(name: str, model: str | None = None) -> dict[str, Any]:
    """Build a 1K transparent Pâte à modeler sprite item for one of CLAY_SPRITE_NAMES."""
    suffix = sprite_suffix(model)
    if name.startswith("basket-") and name.removeprefix("basket-") in BASKET_PICTURES:
        key = name.removeprefix("basket-")
        prompt = BASKET_PROMPT.format(picture=BASKET_PICTURES[key]) + suffix
        size = SPRITE_SIZES["basket"]
    elif name.startswith("mascot-") and name.removeprefix("mascot-") in MASCOT_EXTRA_POSES:
        key = name.removeprefix("mascot-")
        spec = LOOKS["argile"]
        style = spec.get("sprite_style", spec["style"])
        prompt = f"{style} {spec['mascot']}, {MASCOT_EXTRA_POSES[key]}.{suffix}"
        size = SPRITE_SIZES[name]
    elif name.startswith("medallion-") and name.removeprefix("medallion-") in MEDALLION_PICTURES:
        key = name.removeprefix("medallion-")
        prompt = MEDALLION_PROMPT.format(picture=MEDALLION_PICTURES[key]) + suffix
        size = SPRITE_SIZES["medallion"]
    else:
        raise ArtError(f"Unknown clay sprite {name!r}; choose from {', '.join(CLAY_SPRITE_NAMES)}")
    return {
        "prompt": prompt,
        "aspect": "1:1",
        "kind": "sprite",
        "size": size,
        "transparent": True,
        "imageSize": "1K",
    }


def clay_sprite_items(
    names: list[str] | None = None, model: str | None = None
) -> dict[str, dict[str, Any]]:
    selected = list(CLAY_SPRITE_NAMES) if names is None else names
    return {f"argile/{name}.webp": clay_sprite_item(name, model) for name in selected}


def keepsake_asset_item(name: str, model: str | None = None) -> dict[str, Any]:
    """Build a 1K transparent sprite or 2K opaque backdrop item for keepsake/studio assets."""
    suffix = sprite_suffix(model)
    if name.startswith("stamp-") and name.removeprefix("stamp-") in STAMP_PICTURES:
        key = name.removeprefix("stamp-")
        return {
            "prompt": STAMP_PROMPT.format(picture=STAMP_PICTURES[key]) + suffix,
            "aspect": "1:1",
            "kind": "sprite",
            "size": SPRITE_SIZES["stamp"],
            "transparent": True,
            "imageSize": "1K",
        }
    if name.startswith("emblem-") and name.removeprefix("emblem-") in EMBLEM_PICTURES:
        key = name.removeprefix("emblem-")
        return {
            "prompt": EMBLEM_PROMPT.format(picture=EMBLEM_PICTURES[key]) + suffix,
            "aspect": "1:1",
            "kind": "sprite",
            "size": SPRITE_SIZES["emblem"],
            "transparent": True,
            "imageSize": "1K",
        }
    if name in EXTRA_BACKDROPS:
        spec = LOOKS["argile"]
        return {
            "prompt": f"{spec['style']} {EXTRA_BACKDROPS[name]}{CALM_CENTRE}",
            "aspect": "16:9",
            "kind": "backdrop",
            "size": 0,
            "transparent": False,
            "imageSize": "2K",
        }
    raise ArtError(
        f"Unknown keepsake asset {name!r}; choose from {', '.join(KEEPSAKE_ASSET_NAMES)}"
    )


def keepsake_asset_items(
    names: list[str] | None = None, model: str | None = None
) -> dict[str, dict[str, Any]]:
    selected = list(KEEPSAKE_ASSET_NAMES) if names is None else names
    return {f"argile/{name}.webp": keepsake_asset_item(name, model) for name in selected}


def look_items(look: str, assets: list[str], model: str | None = None) -> dict[str, dict[str, Any]]:
    if look not in LOOKS:
        raise ArtError(f"Unknown look {look!r}; choose from {', '.join(LOOKS)}")
    items: dict[str, dict[str, Any]] = {}
    for asset in assets:
        is_backdrop = asset == "backdrop"
        items[f"{look}/{asset}.webp"] = {
            "prompt": prompt_for(look, asset, model),
            "aspect": "16:9" if is_backdrop else "1:1",
            "kind": "backdrop" if is_backdrop else "sprite",
            "size": 0 if is_backdrop else SPRITE_SIZES[asset],
            "transparent": not is_backdrop,
            "imageSize": "2K" if is_backdrop else "1K",
        }
    return items


def planet_items(names: list[str], model: str | None = None) -> dict[str, dict[str, Any]]:
    suffix = sprite_suffix(model)
    items: dict[str, dict[str, Any]] = {}
    for name in names:
        is_diagram = name == "systeme-solaire"
        picture = SOLAR_SYSTEM if is_diagram else PLANET_PICTURES[name]
        items[f"planets/{name}.webp"] = {
            "prompt": PLANET.format(picture=picture) + suffix,
            "aspect": "16:9" if is_diagram else "1:1",
            "kind": "sprite",
            "size": SPRITE_SIZES["diagram" if is_diagram else "planet"],
            "transparent": True,
            "imageSize": "1K",
        }
    return items


def _render_item(raw: bytes, spec: dict[str, Any]) -> bytes:
    if spec["kind"] == "backdrop":
        return backdrop(raw)
    return sprite(raw, int(spec["size"]))


def _generate_items(
    items: dict[str, dict[str, Any]],
    review: Path,
    key: str,
    *,
    max_budget_usd: float | None = None,
) -> None:
    budget = BudgetTracker(max_budget_usd)
    for path, spec in items.items():
        size = IMAGE_SIZE or str(spec["imageSize"])
        est = estimate_image_usd([size], MODEL, mode="standard")
        budget.reserve(est, tier="paid", description=f"Image {MODEL} ({size})")
        try:
            raw = draw(
                spec["prompt"],
                key,
                spec["aspect"],
                transparent=bool(spec["transparent"]),
                size=str(spec["imageSize"]),
            )
        except (ArtError, LimitError) as _error:
            del _error
            budget.refund(est, tier="paid")
            raise
        save_for_review(review, path, _render_item(raw, spec), spec["prompt"])
    if budget.paid_requests:
        print(
            f"Estimated Gemini image spend: ${budget.spent_usd:.4f} ({budget.paid_requests} call(s))",
            file=sys.stderr,
            flush=True,
        )


def generate(
    look: str,
    assets: list[str],
    review: Path,
    key: str,
    *,
    max_budget_usd: float | None = None,
) -> None:
    _generate_items(look_items(look, assets), review, key, max_budget_usd=max_budget_usd)


def card(
    game: str,
    picture: str,
    review: Path,
    key: str,
    *,
    max_budget_usd: float | None = None,
) -> None:
    _validate_game_id(game)
    _generate_items(
        {f"games/{game}.webp": card_item(picture)}, review, key, max_budget_usd=max_budget_usd
    )


def generate_planets(
    review: Path,
    key: str,
    names: list[str],
    *,
    max_budget_usd: float | None = None,
) -> None:
    """Draw the Sun, the eight planets and the solar system, in series."""
    _generate_items(planet_items(names), review, key, max_budget_usd=max_budget_usd)


def generate_avatars(
    review: Path,
    key: str,
    names: list[str],
    *,
    max_budget_usd: float | None = None,
) -> None:
    """Draw the child profile avatars in series."""
    _generate_items(avatar_items(names), review, key, max_budget_usd=max_budget_usd)


def generate_clay_sprites(
    review: Path,
    key: str,
    names: list[str],
    *,
    max_budget_usd: float | None = None,
) -> None:
    """Draw the Pâte à modeler core UI sprites (baskets, snail poses, medallions) in series."""
    _generate_items(clay_sprite_items(names), review, key, max_budget_usd=max_budget_usd)


def generate_keepsake_assets(
    review: Path,
    key: str,
    names: list[str],
    *,
    max_budget_usd: float | None = None,
) -> None:
    """Draw clay keepsake stamps, emblems, and extra backdrops (B4b–B6) in series."""
    _generate_items(keepsake_asset_items(names), review, key, max_budget_usd=max_budget_usd)


def generate_cards(
    review: Path,
    key: str,
    *,
    max_budget_usd: float | None = None,
) -> None:
    """Draw all shared game cards in series, preserving the per-request Gemini delay."""
    _generate_items(
        {f"games/{game}.webp": card_item(picture) for game, picture in GAME_CARD_PICTURES.items()},
        review,
        key,
        max_budget_usd=max_budget_usd,
    )


def batch_submit(
    items: dict[str, dict[str, Any]],
    review: Path,
    key: str,
    model: str | None = None,
    *,
    max_budget_usd: float | None = None,
) -> None:
    """Queue one Paid Batch API job (50% off Standard) for `items` into `review`."""
    if not items:
        raise ArtError("Provide at least one picture to generate")
    active = model or MODEL
    review.mkdir(parents=True, exist_ok=True)
    state_path = review / "batch.json"
    gemini_batch.ensure_no_pending_job(state_path, "use batch-collect", error_cls=ArtError)
    sizes = [IMAGE_SIZE or str(spec["imageSize"]) for spec in items.values()]
    est = estimate_image_usd(sizes, active, mode="batch")
    budget = BudgetTracker(max_budget_usd)
    budget.reserve(est, tier="paid", description=f"Image batch {active}")
    state = gemini_batch.submit_job(
        state_path,
        key=key,
        model=active,
        display_prefix="appforkids-game-art",
        rows=(
            {
                "key": path,
                "request": image_request(
                    spec["prompt"],
                    spec["aspect"],
                    transparent=bool(spec["transparent"]),
                    size=str(spec["imageSize"]),
                    model=active,
                ),
            }
            for path, spec in items.items()
        ),
        metadata={"items": items},
        collect_hint="use batch-collect",
        summary=f"Submitting {len(items)} picture(s) to {active} Batch as {{display}} (est. ${est:.4f})",
        error_cls=ArtError,
    )
    print(f"{state['job']} queued. Use batch-collect {review} to check or collect it.")


def batch_collect(review: Path, key: str, job: str | None = None) -> None:
    """Check a queued image Batch job; once done, save processed WebP files into `review`."""
    state_path = review / "batch.json"

    def _validate(state: dict[str, Any]) -> None:
        if not isinstance(state["items"], dict):
            raise ArtError(f"{state_path}: invalid art batch state types")

    collected = gemini_batch.collect_job(
        state_path,
        key=key,
        required_fields={"items"},
        label="art batch state",
        job=job,
        validate=_validate,
        error_cls=ArtError,
    )
    if collected is None:
        return
    state = collected.state
    items: dict[str, dict[str, Any]] = state["items"]
    model = str(state["model"])
    missing = {path for path in items if not (review / path).is_file()}
    if not missing:
        print(f"{len(items)} picture(s) are ready for review.")
        return
    for row in collected.rows:
        path = row.get("key")
        if path not in missing:
            continue
        try:
            raw = _extract_image_bytes(row["response"])
            spec = items[path]
            save_for_review(review, path, _render_item(raw, spec), spec["prompt"], model=model)
            missing.remove(path)
        except (ArtError, OSError, KeyError, TypeError, ValueError) as error:
            print(f"{path}: {error}", file=sys.stderr)
    if missing:
        raise ArtError(f"No usable Batch picture for: {', '.join(sorted(missing))}")


def items_from_spec(path: Path, model: str | None = None) -> dict[str, dict[str, Any]]:
    """Load batch items from a JSON file mapping output relative paths to card descriptions."""
    raw = read_json(path)
    if not isinstance(raw, dict):
        raise ArtError(f"{path}: expected a JSON object of output path to picture spec")
    items: dict[str, dict[str, Any]] = {}
    for output_path, entry in raw.items():
        if not isinstance(output_path, str):
            raise ArtError(f"{output_path!r}: expected a relative .webp path string")
        _validate_output_path(output_path)
        if isinstance(entry, str):
            items[output_path] = card_item(entry, model)
        elif isinstance(entry, dict) and "picture" in entry:
            items[output_path] = card_item(str(entry["picture"]), model)
        else:
            raise ArtError(f"{output_path}: expected a picture description string or object")
    return items


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_manifest(path: Path = MANIFEST) -> dict[str, Any]:
    if not path.exists():
        return {}
    entries: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return entries


def approve(review: Path, paths: list[str]) -> None:
    """Copy the reviewed pictures into the APK's assets and record how each was drawn."""
    log: dict[str, Any] = read_json(review / "review.json")
    manifest = read_manifest(MANIFEST)
    for path in paths or sorted(log):
        if path not in log:
            raise ArtError(f"{path} was not drawn in {review}")
        _validate_output_path(path, review)
        source = _safe_join(review, path)
        target = _safe_join(ART, path)
        program = log[path].get("program")
        committed: Path | None = None
        program_source: Path | None = None
        if program is not None:
            if not isinstance(program, str):
                raise ArtError(f"{path}: expected a program path")
            program_source = _safe_join(review, program)
            committed = _safe_join(programs_root(ART), program)
            if digest(program_source) != log[path].get("programSha256"):
                raise ArtError(f"{path}: its program changed after it was drawn")
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        if committed is not None and program_source is not None:
            # A code-drawn picture is committed with the program that draws it.
            committed.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(program_source, committed)
        manifest[path] = {**log[path], "sha256": digest(target)}
        print(f"Approved {path}")
    MANIFEST.write_text(
        json.dumps(dict(sorted(manifest.items())), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def programs_root(art_dir: Path) -> Path:
    """Diagram programs sit in app/src/main/diagrams, outside the assets the APK packages."""
    return art_dir.parent.parent


def check(art_dir: Path = ART, programs: Path | None = None) -> None:
    """Every bundled picture is in the manifest with its exact contents, and nothing else is.
    Given the programs' root, each code-drawn picture's program is committed there with the hash
    it was drawn from. A release's staged copy of the art holds pictures only, so it passes none."""
    manifest = read_manifest(art_dir / "manifest.json")
    bundled = {
        path.relative_to(art_dir).as_posix() for path in art_dir.rglob("*.webp") if path.is_file()
    }
    problems = [f"Not approved: {path}" for path in sorted(bundled - set(manifest))]
    problems += [f"Missing: {path}" for path in sorted(set(manifest) - bundled)]
    problems += [
        f"Changed since approval: {path}"
        for path in sorted(set(manifest) & bundled)
        if digest(art_dir / path) != manifest[path]["sha256"]
    ]
    problems += [
        f"Missing: argile/{asset}.webp" for asset in ASSETS if f"argile/{asset}.webp" not in bundled
    ]
    problems += [
        f"Missing: argile/{name}.webp"
        for name in CLAY_SPRITE_NAMES
        if f"argile/{name}.webp" not in bundled
    ]
    problems += [
        f"Missing: argile/{name}.webp"
        for name in KEEPSAKE_ASSET_NAMES
        if f"argile/{name}.webp" not in bundled
    ]
    problems += [
        f"Missing: avatars/{name}.webp"
        for name in AVATAR_PICTURES
        if f"avatars/{name}.webp" not in bundled
    ]
    if programs is not None:
        problems += program_problems(manifest, programs)
    if problems:
        raise ArtError("\n".join(problems))
    print(f"{len(manifest)} approved pictures match the manifest")


def program_problems(manifest: dict[str, Any], root: Path) -> list[str]:
    programs = {
        entry["program"]: entry.get("programSha256")
        for entry in manifest.values()
        if "program" in entry
    }
    committed = {path.relative_to(root).as_posix() for path in (root / "diagrams").glob("*.py")}
    problems = [f"Program not approved: {path}" for path in sorted(committed - set(programs))]
    problems += [f"Program missing: {path}" for path in sorted(set(programs) - committed)]
    problems += [
        f"Program changed since approval: {path}"
        for path in sorted(set(programs) & committed)
        if digest(root / path) != programs[path]
    ]
    return problems


RPM_HELP = "requests per minute; default: 60%% of the model's stored limit (gemini_limits.py)"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    budget_help = "max Paid USD spend for this job (or GEMINI_MAX_BUDGET_USD)"
    looks = commands.add_parser("look", help="draw a look's pictures for review")
    looks.add_argument("look", choices=sorted(LOOKS))
    looks.add_argument("--asset", action="append", choices=ASSETS)
    looks.add_argument("--out", type=Path, required=True)
    looks.add_argument("--rpm", type=float, help=RPM_HELP)
    looks.add_argument("--max-budget-usd", type=float, default=None, help=budget_help)
    cards = commands.add_parser("card", help="draw a game's card picture for review")
    cards.add_argument("game", help="the game ID, such as compter-les-etoiles")
    cards.add_argument("picture", help="what the sticker shows, in English")
    cards.add_argument("--out", type=Path, required=True)
    cards.add_argument("--rpm", type=float, help=RPM_HELP)
    cards.add_argument("--max-budget-usd", type=float, default=None, help=budget_help)
    all_cards = commands.add_parser("cards", help="draw every shared game-card picture for review")
    all_cards.add_argument("--out", type=Path, required=True)
    all_cards.add_argument("--rpm", type=float, help=RPM_HELP)
    all_cards.add_argument("--max-budget-usd", type=float, default=None, help=budget_help)
    planets = commands.add_parser("planets", help="draw the solar-system pictures for review")
    planets.add_argument(
        "--only", action="append", choices=[*PLANET_PICTURES, "systeme-solaire"], default=None
    )
    planets.add_argument("--out", type=Path, required=True)
    planets.add_argument("--rpm", type=float, help=RPM_HELP)
    planets.add_argument("--max-budget-usd", type=float, default=None, help=budget_help)
    avatars = commands.add_parser("avatars", help="draw child profile avatars for review")
    avatars.add_argument("--only", action="append", choices=list(AVATAR_PICTURES), default=None)
    avatars.add_argument("--out", type=Path, required=True)
    avatars.add_argument("--rpm", type=float, help=RPM_HELP)
    avatars.add_argument("--max-budget-usd", type=float, default=None, help=budget_help)
    clay_sprites = commands.add_parser(
        "clay-sprites", help="draw core Pâte à modeler UI sprites for review"
    )
    clay_sprites.add_argument(
        "--only", action="append", choices=list(CLAY_SPRITE_NAMES), default=None
    )
    clay_sprites.add_argument("--out", type=Path, required=True)
    clay_sprites.add_argument("--rpm", type=float, help=RPM_HELP)
    clay_sprites.add_argument("--max-budget-usd", type=float, default=None, help=budget_help)
    keepsake_assets = commands.add_parser(
        "keepsake-assets", help="draw clay stamps, emblems, and extra backdrops for review"
    )
    keepsake_assets.add_argument(
        "--only", action="append", choices=list(KEEPSAKE_ASSET_NAMES), default=None
    )
    keepsake_assets.add_argument("--out", type=Path, required=True)
    keepsake_assets.add_argument("--rpm", type=float, help=RPM_HELP)
    keepsake_assets.add_argument("--max-budget-usd", type=float, default=None, help=budget_help)
    approving = commands.add_parser("approve", help="bundle reviewed pictures in the APK")
    approving.add_argument("review", type=Path)
    approving.add_argument("paths", nargs="*", help="only these, such as games/mon-jeu.webp")
    bsub = commands.add_parser(
        "batch-submit", help="queue one Paid Batch API job (50%% off Standard) for pictures"
    )
    bsub.add_argument("--out", type=Path, required=True)
    bsub.add_argument("--max-budget-usd", type=float, default=None, help=budget_help)
    source_group = bsub.add_mutually_exclusive_group(required=True)
    source_group.add_argument("--cards", action="store_true", help="all shared game cards")
    source_group.add_argument("--planets", action="store_true", help="all solar-system pictures")
    source_group.add_argument("--avatars", action="store_true", help="all child profile avatars")
    source_group.add_argument(
        "--clay-sprites",
        action="store_true",
        help="all core Pâte à modeler UI sprites (baskets, snail poses, medallions)",
    )
    source_group.add_argument(
        "--keepsake-assets",
        action="store_true",
        help="all clay keepsake stamps, emblems, and extra backdrops (B4b–B6)",
    )
    source_group.add_argument("--look", choices=sorted(LOOKS), help="a look's shared pictures")
    source_group.add_argument(
        "--spec", type=Path, help='JSON file: {"games/<id>.webp": "picture description"}'
    )
    bcol = commands.add_parser(
        "batch-collect", help="check a queued Batch job and write reviewed WebP pictures"
    )
    bcol.add_argument("review", type=Path)
    bcol.add_argument("--job", help="batches/… name, if batch-submit lost the response")
    commands.add_parser("check", help="check the bundled pictures against the manifest")
    arguments = parser.parse_args()
    try:
        if getattr(arguments, "rpm", None) is not None:
            set_rpm(arguments.rpm)
        if arguments.command == "look":
            generate(
                arguments.look,
                arguments.asset or list(ASSETS),
                arguments.out,
                api_key("paid"),
                max_budget_usd=arguments.max_budget_usd,
            )
        elif arguments.command == "card":
            card(
                arguments.game,
                arguments.picture,
                arguments.out,
                api_key("paid"),
                max_budget_usd=arguments.max_budget_usd,
            )
        elif arguments.command == "planets":
            names = arguments.only or [*PLANET_PICTURES, "systeme-solaire"]
            generate_planets(
                arguments.out, api_key("paid"), names, max_budget_usd=arguments.max_budget_usd
            )
        elif arguments.command == "avatars":
            names = arguments.only or list(AVATAR_PICTURES)
            generate_avatars(
                arguments.out, api_key("paid"), names, max_budget_usd=arguments.max_budget_usd
            )
        elif arguments.command == "clay-sprites":
            names = arguments.only or list(CLAY_SPRITE_NAMES)
            generate_clay_sprites(
                arguments.out, api_key("paid"), names, max_budget_usd=arguments.max_budget_usd
            )
        elif arguments.command == "keepsake-assets":
            names = arguments.only or list(KEEPSAKE_ASSET_NAMES)
            generate_keepsake_assets(
                arguments.out, api_key("paid"), names, max_budget_usd=arguments.max_budget_usd
            )
        elif arguments.command == "cards":
            generate_cards(arguments.out, api_key("paid"), max_budget_usd=arguments.max_budget_usd)
        elif arguments.command == "batch-submit":
            if arguments.cards:
                items = {
                    f"games/{game}.webp": card_item(picture)
                    for game, picture in GAME_CARD_PICTURES.items()
                }
            elif arguments.planets:
                items = planet_items([*PLANET_PICTURES, "systeme-solaire"])
            elif arguments.avatars:
                items = avatar_items(list(AVATAR_PICTURES))
            elif arguments.clay_sprites:
                items = clay_sprite_items()
            elif arguments.keepsake_assets:
                items = keepsake_asset_items()
            elif arguments.look:
                items = look_items(arguments.look, list(ASSETS))
            else:
                items = items_from_spec(arguments.spec)
            batch_submit(
                items,
                arguments.out,
                api_key("paid"),
                max_budget_usd=arguments.max_budget_usd,
            )
        elif arguments.command == "batch-collect":
            batch_collect(arguments.review, api_key("paid"), arguments.job)
        elif arguments.command == "approve":
            approve(arguments.review, arguments.paths)
        else:
            check(ART, programs_root(ART))
    except (ArtError, DataError, LimitError, OSError, json.JSONDecodeError) as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
