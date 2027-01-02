"""Which texts of a game must have a read-aloud clip (docs/read-aloud.md#which-texts-get-a-clip).

`voiced_parts` decides it for the texts whose clip the definition names, and `clips_by_name` for the
others, such as the title. The recording tool writes that decision into a draft, and `clip_faults`
compares a definition with it. Before the fourth grade every text gets a clip, except those the
author keeps silent. From the fourth grade a text only keeps the clip it has, and the texts of a
group are voiced together or not at all.

Clips are given as `approved`, the manifest's clip keys and their texts.
"""

from collections.abc import Collection, Iterator, Mapping
from functools import cache
from string import ascii_lowercase
from typing import Any

from app_registry import app_of, registry
from audio_bundles import bundle_of, game_ids
from jsonio import DataError

type Part = tuple[dict[str, Any], dict[str, str]]

_FEEDBACK = ("correctFeedback", "retryFeedback")
# The groups that can hold the sound a child needs to answer, for each type of game.
_ANSWER_GROUPS = {
    "tap-to-choose": ("prompt", "choices"),
    "matching": ("tiles",),
    "sorting": ("cards",),
}
# These are one group for the whole game, its variations included.
_GAME_GROUPS = {"left": "tiles", "right": "tiles", "text": "cards", "label": "baskets"}
# « Quelle phrase est bien écrite ? » shows misspelled sentences. A voice corrects the mistake,
# which gives the answer away, so these choices never have a clip.
_SPELLING_PROMPT = "Quelle phrase est "


def from_fourth_grade(game: dict[str, Any]) -> bool:
    """Whether the game's texts stay without new clips."""
    return game.get("year") in registry().app(app_of(game)).upper_grades


def _names_worked_example(game: dict[str, Any]) -> bool:
    """Whether the definition names its own clip for the worked example, as older games do."""
    by_name = f"game-{game['id']}-worked-example"
    entry = (game.get("presentation") or {}).get("workedExample") or {}
    return bool(entry.get("clip", by_name) != by_name)


def _fixed_texts(game: dict[str, Any]) -> dict[str, str]:
    """The texts whose clips the app finds by name, without an entry in the definition."""
    story = game.get("story") or {}
    named = _names_worked_example(game)
    texts = {
        "title": game["title"],
        "instructions": game["instructions"],
        "worked-example": None if named else game["workedExample"],
        "story-intro": story.get("intro"),
        "story-ending": story.get("ending"),
    }
    return {f"game-{game['id']}-{name}": text for name, text in texts.items() if text}


def clips_by_name(game: dict[str, Any], approved: Mapping[str, str]) -> dict[str, str]:
    """The clips the app finds by name that the game must have, with their texts.

    From the fourth grade those are the ones that still say the text: the app plays no other."""
    texts = _fixed_texts(game)
    if from_fourth_grade(game):
        return {key: text for key, text in texts.items() if approved.get(key) == text}
    return texts


@cache
def _game_ids(app_id: str) -> frozenset[str]:
    return frozenset(game_ids(registry().app(app_id)))


def own_clips(game: dict[str, Any], approved: Mapping[str, str]) -> dict[str, str]:
    """The approved clips that the game's definition may name: text to key."""
    fixed = _fixed_texts(game)
    # « game-compter-plus-title » belongs to « compter-plus », not to « compter ».
    ids = sorted({*_game_ids(app_of(game)), game["id"]}, key=len, reverse=True)
    return {
        text: key
        for key, text in sorted(approved.items(), reverse=True)
        if key.startswith(f"game-{game['id']}-")
        and key not in fixed
        and bundle_of(key, ids) == game["id"]
    }


def clip_of(part: dict[str, Any], role: str) -> str | None:
    """The clip that a part of a definition names for one of its texts."""
    clip: str | None = ((part.get("presentation") or {}).get(role) or {}).get("clip")
    return clip


def _question_forms(game: dict[str, Any]) -> Iterator[tuple[str, dict[str, Any]]]:
    for number, question in enumerate(game.get("questions", ()), 1):
        for letter, form in zip(
            ascii_lowercase, [question, *question.get("variations", ())], strict=False
        ):
            yield f"{number}{letter}", form


def spoken_parts(game: dict[str, Any], silent: Collection[str]) -> Iterator[Part]:
    """Each part of a definition that carries a `presentation`, with the text of each role.

    `silent` names the forms whose choices stay without a recording, such as « 3b », or « tiles »
    for the tiles of a matching game (item A10 of the pre-publication checklist).
    """
    unknown = set(silent)
    named = ("workedExample",) if _names_worked_example(game) else ()
    if roles := {role: game[role] for role in (*named, "completionMessage") if game.get(role)}:
        yield game, roles
    for name, form in _question_forms(game):
        roles = {role: form[role] for role in ("prompt", *_FEEDBACK)}
        if name in silent:
            unknown.discard(name)
        else:
            roles |= {f"choice-{n}": text for n, text in enumerate(form["choices"], 1)}
        yield form, roles
    if "pairs" in game:
        unknown.discard("tiles")
        sides = () if "tiles" in silent else ("left", "right")
        for pairs in (game["pairs"], *game.get("pairVariations", ())):
            for pair in pairs:
                yield pair, {role: pair[role] for role in (*sides, *_FEEDBACK)}
    for basket in game.get("baskets", ()):
        yield basket, {"label": basket["label"]}
    if "items" in game:
        for items in (game["items"], *game.get("itemVariations", ())):
            for item in items:
                yield item, {role: item[role] for role in ("text", *_FEEDBACK)}
    if unknown:
        raise DataError(f"{game['id']}: no form {', '.join(sorted(unknown))} to keep silent")


def _nameable_parts(
    game: dict[str, Any], approved: Mapping[str, str], silent: Collection[str]
) -> list[Part]:
    """The spoken parts, with the worked example when no clip by name says it."""
    parts = list(spoken_parts(game, silent))
    if (
        not _names_worked_example(game)
        and approved.get(f"game-{game['id']}-worked-example") != game["workedExample"]
    ):
        example = {"workedExample": game["workedExample"]}
        if parts and parts[0][0] is game:
            parts[0] = (game, example | parts[0][1])
        else:
            parts.insert(0, (game, example))
    return parts


def _group(role: str) -> str:
    return "choices" if role.startswith("choice-") else _GAME_GROUPS.get(role, role)


def _misspelled(part: dict[str, Any], role: str) -> bool:
    return _group(role) == "choices" and part["prompt"].startswith(_SPELLING_PROMPT)


def _check_needed(game: dict[str, Any], needed: Collection[str]) -> None:
    if not (game.get("audioBased") is True and from_fourth_grade(game)):
        raise DataError(f"{game['id']}: --voice is only for a game with audioBased, from P4")
    groups = _ANSWER_GROUPS[game["type"]]
    if unknown := set(needed) - set(groups):
        raise DataError(
            f"{game['id']}: no group {', '.join(sorted(unknown))} to voice;"
            f" expected {' or '.join(groups)}"
        )


def voiced_parts(
    game: dict[str, Any],
    approved: Mapping[str, str],
    silent: Collection[str] = (),
    needed: Collection[str] = (),
) -> list[Part]:
    """The spoken parts, each with only the texts whose clip the definition must name.

    From the fourth grade a group is voiced when every text in it has an approved clip, or will have
    one: the missing clips of the `needed` groups of an audio-based game, such as « choices », are
    going to be recorded.
    """
    if needed:
        _check_needed(game, needed)
    if not from_fourth_grade(game):
        return list(spoken_parts(game, silent))
    parts = _nameable_parts(game, approved, silent)
    available = own_clips(game, approved).keys() | {
        text
        for part, roles in parts
        for role, text in roles.items()
        if _group(role) in needed and not _misspelled(part, role)
    }

    def key(index: int, role: str) -> tuple[int, str]:
        return (-1 if role in _GAME_GROUPS else index), _group(role)

    incomplete = {
        key(index, role)
        for index, (part, roles) in enumerate(parts)
        for role, text in roles.items()
        if text not in available and approved.get(clip_of(part, role) or "") != text
    }
    return [
        (
            part,
            {
                role: text
                for role, text in roles.items()
                if key(index, role) not in incomplete and not _misspelled(part, role)
            },
        )
        for index, (part, roles) in enumerate(parts)
    ]


def forms_without_sound(game: dict[str, Any], voiced: Collection[Part]) -> list[str]:
    """The forms of an audio-based game that no voiced group lets a child answer, and the groups
    that could: « 2b (prompt or choices) ». `voiced` comes from `voiced_parts`."""
    if not game.get("audioBased"):
        return []
    groups = _ANSWER_GROUPS[game["type"]]
    if game["type"] != "tap-to-choose":
        named = {_group(role) for _, roles in voiced for role in roles}
        return [] if named & set(groups) else [f"every board ({' or '.join(groups)})"]
    roles_of = {id(part): roles for part, roles in voiced}
    missing = []
    for name, form in _question_forms(game):
        if not {_group(role) for role in roles_of[id(form)]} & set(groups):
            able = [
                group for group in groups if group == "prompt" or not _misspelled(form, "choice-1")
            ]
            missing.append(f"form {name} ({' or '.join(able)})")
    return missing


def clip_faults(
    game: dict[str, Any], approved: Mapping[str, str], bundled: Collection[str]
) -> list[str]:
    """What is wrong with the clips of a game from the fourth grade on; nothing when it is right.

    `bundled` holds the keys of the recordings that are on disk."""
    faults = [
        f"{key}.mp3 is not bundled" for key in clips_by_name(game, approved) if key not in bundled
    ]
    names = {id(form): f"form {name} " for name, form in _question_forms(game)}
    voiced = voiced_parts(game, approved)
    for (part, roles), (_, must) in zip(_nameable_parts(game, approved, ()), voiced, strict=True):
        for role, text in roles.items():
            where = f"{names.get(id(part), '')}{role} {text!r}"
            clip = clip_of(part, role)
            if clip is None:
                if role in must:
                    faults.append(f"{where}: its approved clip is not named")
            elif approved.get(clip) != text:
                faults.append(f"{where}: {clip} is not approved for this text")
            elif clip not in bundled:
                faults.append(f"{where}: {clip}.mp3 is not bundled")
            elif _misspelled(part, role):
                faults.append(f"{where}: a misspelled choice has clip {clip}")
            elif role not in must:
                faults.append(f"{where}: other {_group(role)} have no clip; voice all or none")
    faults += [
        f"{form}: an audio-based game needs a complete voiced group here"
        for form in forms_without_sound(game, voiced)
    ]
    return faults
