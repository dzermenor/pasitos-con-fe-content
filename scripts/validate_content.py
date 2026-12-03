#!/usr/bin/env python3
"""Validate every story (schema 2) using only Python's standard library.

Mirrors StoryContentValidator in the Android app: keep both in sync. The editorial rules for new
content (retired mechanics and game variety) live only here: the app must keep playing stories
already released with the older mechanics.
"""

import json
import sys
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
SCHEMA_VERSION = 2
MIN_READING_SCENES = 2
MAX_ITEMS = 6
# A busy picture (every animal leaving the ark) may hold more things to find than a row of items.
MAX_SPOTS = 12
MAX_WRONG_ITEMS = 4
# App versionCode that first shipped each mechanic. When a release adds one, add it here
# with the new versionCode: stories using it must then declare that minAppVersion.
INTERACTION_MIN_APP_VERSION = {
    "COLLECT": 1,
    "HOLD": 1,
    "SWIPE": 1,
    "TIMING": 1,
    "DELIVER": 1,
    "CHOICE": 1,
    "FIND": 2,
    "ORDER": 2,
    "MEMORY": 2,
    "PUZZLE": 2,
    "CATCH": 2,
    "RHYTHM": 2,
    "SCRATCH": 2,
    "COUNT": 2,
    "TRUE_FALSE": 2,
}
# Games played on the scene's own illustration, which must therefore have one.
ON_SCENE_IMAGE = {"PUZZLE", "SCRATCH"}
MAX_ORDER_STEPS = 5
MIN_ORDER_STEPS = 3
SPOT_RADIUS_RANGE = (0.03, 0.25)
MEMORY_CARDS = (2, 6)
PUZZLE_GRID = (2, 3)
MAX_CATCH = 8
FALL_MILLIS = (1200, 6000)
RHYTHM_COUNT = (2, 10)
BEAT_MILLIS = (500, 2000)


def in_range(value, bounds) -> bool:
    low, high = bounds
    return isinstance(value, int) and not isinstance(value, bool) and low <= value <= high


def validate_cards(cards, label, prefix, errors):
    labels = [card.get("label") for card in cards]
    if any(not text for text in labels):
        errors.append(f"{prefix}: {label} require a label")
    # Labels name each card for screen readers, so two equal ones could not be told apart.
    if len(labels) != len(set(labels)):
        errors.append(f"{prefix}: {label} labels must be unique")
    for i, card in enumerate(cards):
        validate_asset(card.get("image"), f"{prefix}.{label}[{i}].image", errors)


MAX_TRACE_POINTS = 16
TRACE_TOLERANCE = (0.03, 0.2)


def validate_visual(visual, kind, prefix, errors):
    """HOLD and SWIPE may be played on the illustration: a SLING or a TRACE."""
    label = f"{prefix}.visual"
    if not isinstance(visual, dict):
        errors.append(f"{label} must be an object")
        return
    points = [p for p in (visual.get("anchor"), visual.get("target")) if p is not None] + (visual.get("path") or [])
    if any(not (is_number(p.get("x")) and is_number(p.get("y")) and 0 <= p["x"] <= 1 and 0 <= p["y"] <= 1) for p in points):
        errors.append(f"{label} points must have x and y between 0 and 1")
    validate_asset(visual.get("itemImage"), f"{label}.itemImage", errors)
    validate_asset(visual.get("afterImage"), f"{label}.afterImage", errors)
    if visual.get("kind") == "SLING":
        if kind != "HOLD":
            errors.append(f"{label}: SLING only works with HOLD")
        if visual.get("anchor") is None or visual.get("target") is None:
            errors.append(f"{label}: SLING requires anchor and target")
    elif visual.get("kind") == "TRACE":
        if kind != "SWIPE":
            errors.append(f"{label}: TRACE only works with SWIPE")
        if not 2 <= len(visual.get("path") or []) <= MAX_TRACE_POINTS:
            errors.append(f"{label}: TRACE path needs between 2 and {MAX_TRACE_POINTS} points")
        tolerance = visual.get("tolerance")
        low, high = TRACE_TOLERANCE
        if tolerance is not None and not (is_number(tolerance) and low <= tolerance <= high):
            errors.append(f"{label}: TRACE tolerance must be between {low} and {high}")
    else:
        errors.append(f"{label}: unknown kind {visual.get('kind')!r}")


def validate_new_game(kind, interaction, prefix, errors):
    if not interaction.get("hint"):
        errors.append(f"{prefix}: {kind} hint is required")
    if kind == "MEMORY":
        cards = interaction.get("cards") or []
        if not MEMORY_CARDS[0] <= len(cards) <= MEMORY_CARDS[1]:
            errors.append(f"{prefix}: MEMORY cards needs between {MEMORY_CARDS[0]} and {MEMORY_CARDS[1]} cards")
        validate_cards(cards, "cards", prefix, errors)
    elif kind == "PUZZLE":
        grid = interaction.get("gridSize")
        if grid is not None and not in_range(grid, PUZZLE_GRID):
            errors.append(f"{prefix}: PUZZLE gridSize must be between {PUZZLE_GRID[0]} and {PUZZLE_GRID[1]}")
    elif kind == "CATCH":
        if not interaction.get("itemLabel"):
            errors.append(f"{prefix}: CATCH itemLabel is required")
        if not in_range(interaction.get("count"), (1, MAX_CATCH)):
            errors.append(f"{prefix}: CATCH count must be between 1 and {MAX_CATCH}")
        fall = interaction.get("fallMillis")
        if fall is not None and not in_range(fall, FALL_MILLIS):
            errors.append(f"{prefix}: CATCH fallMillis must be between {FALL_MILLIS[0]} and {FALL_MILLIS[1]}")
        validate_asset(interaction.get("itemImage"), f"{prefix}.itemImage", errors)
        for i, image in enumerate(interaction.get("itemImages") or []):
            validate_asset(image, f"{prefix}.itemImages[{i}]", errors)
        validate_asset(interaction.get("catcherImage"), f"{prefix}.catcherImage", errors)
    elif kind == "COUNT":
        if not interaction.get("wrongResponse"):
            errors.append(f"{prefix}: COUNT wrongResponse is required")
        questions = interaction.get("questions") or []
        if not 1 <= len(questions) <= 3:
            errors.append(f"{prefix}: COUNT questions needs between 1 and 3")
        for i, question in enumerate(questions):
            options = question.get("options") or []
            if not question.get("prompt"):
                errors.append(f"{prefix}: COUNT questions[{i}].prompt is required")
            if not 2 <= len(options) <= 4 or len(set(options)) != len(options):
                errors.append(f"{prefix}: COUNT questions[{i}].options needs 2 to 4 different numbers")
            if any(not isinstance(o, int) or not 0 <= o <= 20 for o in options):
                errors.append(f"{prefix}: COUNT questions[{i}].options must be whole numbers from 0 to 20")
            if question.get("answer") not in options:
                errors.append(f"{prefix}: COUNT questions[{i}].answer must be one of its options")
            validate_asset(question.get("image"), f"{prefix}.questions[{i}].image", errors)
    elif kind == "TRUE_FALSE":
        if not interaction.get("wrongResponse"):
            errors.append(f"{prefix}: TRUE_FALSE wrongResponse is required")
        statements = interaction.get("statements") or []
        if not 2 <= len(statements) <= 5:
            errors.append(f"{prefix}: TRUE_FALSE statements needs between 2 and 5")
        answers = [s.get("answer") for s in statements]
        if any(not isinstance(a, bool) for a in answers):
            errors.append(f"{prefix}: TRUE_FALSE every statement needs answer true or false")
        elif True not in answers or False not in answers:
            errors.append(f"{prefix}: TRUE_FALSE needs at least one true and one false statement")
        for i, statement in enumerate(statements):
            if not statement.get("text"):
                errors.append(f"{prefix}: TRUE_FALSE statements[{i}].text is required")
            if not statement.get("explanation"):
                errors.append(f"{prefix}: TRUE_FALSE statements[{i}].explanation is required")
    elif kind == "RHYTHM":
        if not in_range(interaction.get("count"), RHYTHM_COUNT):
            errors.append(f"{prefix}: RHYTHM count must be between {RHYTHM_COUNT[0]} and {RHYTHM_COUNT[1]}")
        period = interaction.get("periodMillis")
        if period is not None and not in_range(period, BEAT_MILLIS):
            errors.append(f"{prefix}: RHYTHM periodMillis must be between {BEAT_MILLIS[0]} and {BEAT_MILLIS[1]}")
        walkers = interaction.get("walkers") or []
        walker_images = interaction.get("walkerImages") or []
        if walkers:
            if len(walkers) != interaction.get("count"):
                errors.append(f"{prefix}: RHYTHM walkers needs one entry per beat (count)")
            if any(not isinstance(w, str) or not w.strip() for w in walkers):
                errors.append(f"{prefix}: RHYTHM walkers must be non-empty emoji strings")
        if walker_images and len(walker_images) != interaction.get("count"):
            errors.append(f"{prefix}: RHYTHM walkerImages needs one image per beat (count)")
        for i, image in enumerate(walker_images):
            validate_asset(image, f"{prefix}.walkerImages[{i}]", errors)
        validate_asset(interaction.get("goalImage"), f"{prefix}.goalImage", errors)
        has_goal = bool(interaction.get("goalImage")) or (isinstance(interaction.get("goal"), str) and interaction["goal"].strip())
        if (walkers or walker_images) and not has_goal:
            errors.append(f"{prefix}: RHYTHM goal or goalImage is required with walkers")


def is_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def validate_find(interaction, prefix, errors):
    for field in ("itemLabel", "hint"):
        if not interaction.get(field):
            errors.append(f"{prefix}: FIND {field} is required")
    spots = interaction.get("spots") or []
    decoys = interaction.get("decoys") or []
    if not 1 <= len(spots) <= MAX_SPOTS:
        errors.append(f"{prefix}: FIND spots needs between 1 and {MAX_SPOTS} spots")
    if len(decoys) > MAX_SPOTS:
        errors.append(f"{prefix}: FIND decoys allows at most {MAX_SPOTS}")
    for group, places in (("spots", spots), ("decoys", decoys)):
        for i, spot in enumerate(places):
            x, y = spot.get("x"), spot.get("y")
            if not (is_number(x) and is_number(y) and 0 <= x <= 1 and 0 <= y <= 1):
                errors.append(f"{prefix}: FIND {group}[{i}] x and y must be between 0 and 1")
            radius = spot.get("radius")
            low, high = SPOT_RADIUS_RANGE
            if radius is not None and not (is_number(radius) and low <= radius <= high):
                errors.append(f"{prefix}: FIND {group}[{i}].radius must be between {low} and {high}")
            area = spot.get("area")
            if area is not None:
                values = [area.get(k) for k in ("left", "top", "right", "bottom")]
                if not (all(is_number(v) and 0 <= v <= 1 for v in values) and values[0] < values[2] and values[1] < values[3]):
                    errors.append(f"{prefix}: FIND {group}[{i}].area needs 0..1 values with left < right and top < bottom")
    for i, decoy in enumerate(decoys):
        if not decoy.get("response"):
            errors.append(f"{prefix}: FIND decoys[{i}].response is required")
    count = interaction.get("count")
    if count is not None and not (isinstance(count, int) and 1 <= count <= len(spots)):
        errors.append(f"{prefix}: FIND count must be between 1 and the number of spots")
    # Never open-ended: the "Busca" list always says who or what to look for, so every spot is
    # named (label, and an icon to recognise it without reading). `count` (any few of many) and
    # `decoys` (kind answers for look-alikes) are extras on top of the list, not instead of it.
    for i, spot in enumerate(spots):
        if not spot.get("label"):
            errors.append(f"{prefix}: FIND spots[{i}].label is required: always say who or what to look for")
        if not spot.get("icon"):
            errors.append(f"{prefix}: FIND spots[{i}].icon is required next to its label")


def validate_order(interaction, prefix, errors):
    if not interaction.get("hint"):
        errors.append(f"{prefix}: ORDER hint is required")
    steps = interaction.get("steps") or []
    if not MIN_ORDER_STEPS <= len(steps) <= MAX_ORDER_STEPS:
        errors.append(f"{prefix}: ORDER steps needs between {MIN_ORDER_STEPS} and {MAX_ORDER_STEPS} steps")
    labels = [step.get("label") for step in steps]
    if any(not label for label in labels):
        errors.append(f"{prefix}: ORDER steps require a label")
    # Labels name each card for screen readers, so two equal ones could not be told apart.
    if len(labels) != len(set(labels)):
        errors.append(f"{prefix}: ORDER steps labels must be unique")
    for i, step in enumerate(steps):
        validate_asset(step.get("image"), f"{prefix}.steps[{i}].image", errors)


def read_json(path: Path):
    with path.open(encoding="utf-8") as source:
        return json.load(source)


def safe_relative_path(value: str) -> bool:
    path = Path(value)
    return bool(value) and not path.is_absolute() and ".." not in path.parts


def valid_asset_url(value) -> bool:
    if value is None:
        return True
    if not isinstance(value, str) or not value:
        return False
    parsed = urlparse(value)
    if parsed.scheme:
        return parsed.scheme == "https" and bool(parsed.netloc)
    return safe_relative_path(value)


def validate_asset(value, label, errors):
    if not valid_asset_url(value):
        errors.append(f"{label} must be HTTPS, relative, or null")
    elif value and not urlparse(value).scheme and not (ROOT / value).is_file():
        errors.append(f"{label} points to a missing file: {value}")


def validate_collect_images(interaction, count, prefix, errors):
    item_images = interaction.get("itemImages") or []
    wrong_images = interaction.get("wrongItemImages") or []
    if isinstance(count, int) and len(item_images) > count:
        errors.append(f"{prefix}: COLLECT itemImages cannot exceed count")
    if len(wrong_images) > MAX_WRONG_ITEMS:
        errors.append(f"{prefix}: COLLECT wrongItemImages allows at most {MAX_WRONG_ITEMS}")
    # Screen reader users rely on the label to tell wrong items apart.
    if wrong_images and not interaction.get("wrongItemLabel"):
        errors.append(f"{prefix}: COLLECT wrongItemLabel is required with wrongItemImages")
    for i, image in enumerate(item_images):
        validate_asset(image, f"{prefix}.itemImages[{i}]", errors)
    for i, image in enumerate(wrong_images):
        validate_asset(image, f"{prefix}.wrongItemImages[{i}]", errors)


def validate_interaction(interaction, prefix, errors):
    if not isinstance(interaction, dict):
        errors.append(f"{prefix}: interaction must be an object")
        return
    kind = interaction.get("type")
    if kind not in INTERACTION_MIN_APP_VERSION:
        errors.append(f"{prefix}: unknown interaction type {kind!r}")
    elif kind in ("COLLECT", "DELIVER"):
        count = interaction.get("count")
        if not isinstance(count, int) or not 1 <= count <= MAX_ITEMS:
            errors.append(f"{prefix}: {kind} count must be between 1 and {MAX_ITEMS}")
        if not interaction.get("itemLabel"):
            errors.append(f"{prefix}: {kind} itemLabel is required")
        if kind == "DELIVER":
            if not interaction.get("itemImage"):
                errors.append(f"{prefix}: DELIVER itemImage is required")
            for field in ("targetLabel", "hint"):
                if not interaction.get(field):
                    errors.append(f"{prefix}: DELIVER {field} is required")
        validate_asset(interaction.get("itemImage"), f"{prefix}.itemImage", errors)
        if kind == "COLLECT":
            validate_collect_images(interaction, count, prefix, errors)
    elif kind in ("HOLD", "SWIPE"):
        if not interaction.get("hint"):
            errors.append(f"{prefix}: {kind} hint is required")
        if interaction.get("visual") is not None:
            validate_visual(interaction["visual"], kind, prefix, errors)
        duration = interaction.get("durationMillis")
        if kind == "HOLD" and duration is not None and not (isinstance(duration, int) and 500 <= duration <= 5000):
            errors.append(f"{prefix}: HOLD durationMillis must be between 500 and 5000")
    elif kind == "TIMING":
        if not interaction.get("hint"):
            errors.append(f"{prefix}: TIMING hint is required")
        period = interaction.get("periodMillis")
        if period is not None and not (isinstance(period, int) and 800 <= period <= 4000):
            errors.append(f"{prefix}: TIMING periodMillis must be between 800 and 4000")
        validate_asset(interaction.get("itemImage"), f"{prefix}.itemImage", errors)
    elif kind == "CHOICE":
        options = interaction.get("options") or []
        if not 2 <= len(options) <= 4:
            errors.append(f"{prefix}: CHOICE needs between 2 and 4 options")
        ids = [option.get("id") for option in options]
        if len(ids) != len(set(ids)):
            errors.append(f"{prefix}: CHOICE option ids must be unique")
        if any(not option.get("id") or not option.get("label") for option in options):
            errors.append(f"{prefix}: CHOICE options require id and label")
        # Every option needs something to say: its own response or the shared one.
        if not interaction.get("response") and any(not option.get("response") for option in options):
            errors.append(f"{prefix}: CHOICE response is required unless every option has its own response")
        correct = interaction.get("correctOptionId")
        if correct is not None and correct not in ids:
            errors.append(f"{prefix}: CHOICE correctOptionId must match an option id")
    elif kind == "FIND":
        validate_find(interaction, prefix, errors)
    elif kind == "ORDER":
        validate_order(interaction, prefix, errors)
    elif kind in ("MEMORY", "PUZZLE", "CATCH", "RHYTHM", "SCRATCH", "COUNT", "TRUE_FALSE"):
        validate_new_game(kind, interaction, prefix, errors)


def retired_reason(interaction):
    """Basic mechanics retired for new content, or None.

    The app still plays them, because stories already released on main use them, so this check
    lives only here and never in the app's validator. A story that is created or reworked must use
    the newer games instead.
    """
    kind = interaction.get("type")
    if kind == "FIND":
        return "FIND (tap things on the illustration) was removed: nobody understood it at first and taps failed"
    if kind == "SWIPE":
        return "SWIPE is retired: the plain pill is abstract and the traced path (TRACE) was removed after testing"
    if kind == "DELIVER":
        return "DELIVER (dragging items to targets) is retired: use CATCH, MEMORY, PUZZLE or a reading scene"
    if kind == "TIMING":
        return "TIMING (the circling dial) is retired: use HOLD with a SLING visual, RHYTHM or a reading scene"
    if kind == "HOLD" and interaction.get("visual") is None:
        return "HOLD without a SLING visual (the loading bar) is retired"
    if kind == "COLLECT" and not interaction.get("wrongItemImages"):
        return "COLLECT without wrong items (tap every item) is retired: add wrongItemImages or use another game"
    return None


def validate_variety(label, scenes, errors):
    """No game repeats in a story, and never two equal games in a row.

    The penultimate ORDER review and the final CHOICE reflection are part of every story, so they
    are left out of the count (a CHOICE quiz in the middle of the story still counts once).
    """
    kinds = [
        scene["interaction"].get("type") if isinstance(scene.get("interaction"), dict) else None
        for scene in scenes
    ]
    for index in range(1, len(kinds)):
        if kinds[index] is not None and kinds[index] == kinds[index - 1]:
            errors.append(f"{label}.scenes[{index}]: {kinds[index]} repeats the previous scene's game")
    counted = kinds[:-2] if len(kinds) >= 2 else kinds
    for kind in sorted({kind for kind in counted if kind is not None}):
        uses = counted.count(kind)
        if uses > 1:
            errors.append(f"{label}: {kind} is used {uses} times; each game may appear only once per story")


def is_activity(scene) -> bool:
    interaction = scene.get("interaction")
    return isinstance(interaction, dict) and interaction.get("type") != "CHOICE"


def validate_story(item, errors):
    path_value = item.get("path", "")
    if not safe_relative_path(path_value):
        errors.append(f"Catalog path is unsafe: {path_value!r}")
        return

    path = ROOT / path_value
    if not path.is_file():
        errors.append(f"Story file does not exist: {path_value}")
        return

    try:
        story = read_json(path)
    except (OSError, json.JSONDecodeError) as error:
        errors.append(f"Cannot read {path_value}: {error}")
        return

    label = story.get("id", path_value)
    if story.get("schemaVersion") != SCHEMA_VERSION:
        errors.append(f"{label}: schemaVersion must be {SCHEMA_VERSION}")
    if story.get("id") != item.get("id"):
        errors.append(f"{label}: id does not match catalog")
    if story.get("version") != item.get("version"):
        errors.append(f"{label}: version does not match catalog")
    for field in ("title", "subtitle", "bibleReference"):
        if not story.get(field):
            errors.append(f"{label}: {field} is required")
    if story.get("estimatedMinutes") not in range(1, 31):
        errors.append(f"{label}: estimatedMinutes must be between 1 and 30")
    source = story.get("source")
    if not isinstance(source, dict):
        errors.append(f"{label}: source is required")
    else:
        for field in ("narrative", "verseTranslation", "license"):
            if not source.get(field):
                errors.append(f"{label}.source: {field} is required")
    validate_asset(story.get("coverImage"), f"{label}.coverImage", errors)

    scenes = story.get("scenes")
    if not isinstance(scenes, list) or not scenes:
        errors.append(f"{label}: scenes must not be empty")
        return

    ids = [scene.get("id") for scene in scenes]
    if len(ids) != len(set(ids)):
        errors.append(f"{label}: scene ids must be unique")
    if scenes[0].get("interaction") is not None:
        errors.append(f"{label}: first scene must be a cover without interaction")
    last_interaction = scenes[-1].get("interaction") or {}
    if last_interaction.get("type") != "CHOICE":
        errors.append(f"{label}: last scene must be a CHOICE reflection")
    # Every story reviews what happened, in order, right before the final reflection.
    review = (scenes[-2].get("interaction") or {}) if len(scenes) >= 2 else {}
    if review.get("type") != "ORDER":
        errors.append(f"{label}: the scene before the final reflection must be an ORDER review of the story")

    first_activity = next((index for index, scene in enumerate(scenes) if is_activity(scene)), None)
    if first_activity is not None:
        reading = sum(scene.get("interaction") is None for scene in scenes[1:first_activity])
        if reading < MIN_READING_SCENES:
            errors.append(f"{label}: at least two reading scenes must precede interactions")

    for index, scene in enumerate(scenes):
        prefix = f"{label}.scenes[{index}]"
        for field in ("id", "title"):
            if not scene.get(field):
                errors.append(f"{prefix}: {field} is required")
        verse = scene.get("verse")
        if verse is not None and (not verse.get("text") or not verse.get("reference")):
            errors.append(f"{prefix}: verse text and reference are required")
        validate_asset(scene.get("image"), f"{prefix}.image", errors)
        if scene.get("interaction") is not None:
            validate_interaction(scene["interaction"], prefix, errors)
            kind = scene["interaction"].get("type") if isinstance(scene["interaction"], dict) else None
            if kind in ON_SCENE_IMAGE and not scene.get("image"):
                errors.append(f"{prefix}: image is required for a {kind} interaction")
            reason = retired_reason(scene["interaction"]) if kind else None
            if reason:
                errors.append(f"{prefix}: {reason}")

    validate_variety(label, scenes, errors)

    # Older apps reject unknown mechanics, so the catalog must keep the story away from them.
    kinds = {scene["interaction"].get("type") for scene in scenes if isinstance(scene.get("interaction"), dict)}
    required = max((INTERACTION_MIN_APP_VERSION.get(kind, 1) for kind in kinds), default=1)
    declared = item.get("minAppVersion", 1)
    if isinstance(declared, int) and 1 <= declared < required:
        errors.append(f"{label}: catalog minAppVersion must be at least {required} for the mechanics it uses")


APP_UPDATE_KEYS = ("minSupportedVersionCode", "recommendedVersionCode")


def validate_app_update(catalog, errors):
    """Optional `appUpdate` block: asks installed apps to update (see PASAR_DE_DEV_A_MAIN.md)."""
    if "appUpdate" not in catalog:
        return
    block = catalog["appUpdate"]
    if not isinstance(block, dict):
        errors.append("catalog.appUpdate must be an object")
        return
    for key in block:
        if key not in APP_UPDATE_KEYS:
            errors.append(f"catalog.appUpdate.{key} is not an allowed key (use {' or '.join(APP_UPDATE_KEYS)})")
    for key in APP_UPDATE_KEYS:
        value = block.get(key)
        # bool is an int in Python: true/false must not pass as a versionCode.
        if key in block and (not isinstance(value, int) or isinstance(value, bool) or value < 1):
            errors.append(f"catalog.appUpdate.{key} must be an integer versionCode of at least 1")
    minimum, recommended = block.get(APP_UPDATE_KEYS[0]), block.get(APP_UPDATE_KEYS[1])
    both_valid = all(isinstance(v, int) and not isinstance(v, bool) for v in (minimum, recommended))
    if both_valid and minimum > recommended:
        errors.append(
            "catalog.appUpdate.minSupportedVersionCode must not be greater than recommendedVersionCode "
            "(the required update already covers the suggested one)"
        )


def main() -> int:
    errors = []
    try:
        catalog = read_json(ROOT / "catalog.json")
    except (OSError, json.JSONDecodeError) as error:
        print(f"Cannot read catalog.json: {error}", file=sys.stderr)
        return 1

    if catalog.get("schemaVersion") != 1:
        errors.append("catalog.schemaVersion must be 1")
    validate_app_update(catalog, errors)
    stories = catalog.get("stories")
    if not isinstance(stories, list):
        errors.append("catalog.stories must be an array")
        stories = []
    catalog_ids = [item.get("id") for item in stories]
    if len(catalog_ids) != len(set(catalog_ids)):
        errors.append("catalog story ids must be unique")

    for item in stories:
        if not item.get("id"):
            errors.append("catalog story id is required")
        if not isinstance(item.get("version"), int) or item.get("version", 0) < 1:
            errors.append(f"catalog item {item.get('id')!r}: version must be at least 1")
        min_app = item.get("minAppVersion", 1)
        if not isinstance(min_app, int) or isinstance(min_app, bool) or min_app < 1:
            errors.append(f"catalog item {item.get('id')!r}: minAppVersion must be an integer of at least 1")
        validate_story(item, errors)

    if errors:
        print("Content validation failed:", file=sys.stderr)
        for error in errors:
            print(f"- {error}", file=sys.stderr)
        return 1

    print(f"Content valid: {len(stories)} story/stories")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
