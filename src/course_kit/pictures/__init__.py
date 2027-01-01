"""Pictures of everyday and technical objects, found by the words that name them (standard library only).

``index.json`` maps each picture to English and French words, ``art/<name>.svg`` is the drawing. A
course adds or replaces pictures with its own ``assets/pictures/<name>.svg``. Vehicles face right.
Entries with ``parts`` are built from Manim shapes in ``course_kit.video.drawings`` instead.
"""

from __future__ import annotations

import json
import re
from difflib import get_close_matches
from functools import cache
from pathlib import Path
from typing import NamedTuple

FOLDER = Path(__file__).resolve().parent
COURSE_FOLDER = Path("assets/pictures")
_ARTICLES = re.compile(r"^(?:an?|the|by|une?|l[ea]|les|en)\s+", re.IGNORECASE)


class Mention(NamedTuple):
    name: str
    word: str  # as written in the text, without its article
    start: int


@cache
def _index() -> dict:
    return json.loads((FOLDER / "index.json").read_text(encoding="utf-8"))


def names(root: Path | None = None) -> list[str]:
    own = (root / COURSE_FOLDER).glob("*.svg") if root else ()
    return sorted({*_index()["pictures"], *(p.stem for p in own)})


def path(name: str, root: Path | None = None) -> Path:
    """The SVG file of a picture. An unknown name raises with the closest names."""
    known = names(root)
    if name not in known:
        similar = [m.name for m in mentions(name)] + get_close_matches(name, known, 4)
        hint = f" Did you mean {', '.join(dict.fromkeys(similar))}?" if similar else ""
        raise ValueError(f"No picture named {name!r}.{hint} List them with: course-kit pictures")
    own = root / COURSE_FOLDER / f"{name}.svg" if root else None
    return own if own and own.is_file() else FOLDER / "art" / f"{name}.svg"


def drawn(name: str, root: Path | None = None) -> bool:
    """Whether Manim shapes make this picture. A course's own file has priority."""
    return "parts" in _index()["pictures"].get(name, {}) and path(name, root).is_relative_to(FOLDER)


def moves(name: str) -> bool:
    """Whether the picture shows something that travels, such as a vehicle."""
    return bool(_index()["pictures"].get(name, {}).get("move"))


@cache
def _words(language: str) -> tuple[re.Pattern, dict[str, str | None]]:
    index = _index()
    lookup: dict[str, str | None] = {}
    for name, entry in index["pictures"].items():
        lookup.update({word.casefold(): name for word in entry[language]})
    lookup.update({phrase.casefold(): None for phrase in index["ignore"][language]})
    plural = "s|es" if language == "en" else "s|x"
    options = "|".join(re.escape(w) for w in sorted(lookup, key=len, reverse=True))
    return re.compile(rf"(?<![\w-])({options})(?:{plural})?(?![\w-])", re.IGNORECASE), lookup


def mentions(text: str, language: str = "en", limit: int = 3) -> list[Mention]:
    """The things a text names, in order and once each.

    Ideas such as speed or a question also have a picture. They count only when no object is named.
    """
    pattern, lookup = _words(language if language in ("en", "fr") else "en")
    found: dict[str, Mention] = {}
    for match in pattern.finditer(text.replace("’", "'")):
        name = lookup[match[1].casefold()]
        if name:
            word = _ARTICLES.sub("", text[match.start() : match.end()])
            found.setdefault(name, Mention(name, word, match.start()))
    objects = [m for m in found.values() if not _index()["pictures"][m.name].get("weak")]
    return (objects or list(found.values()))[:limit]


def command(args) -> int:
    from course_kit.registry import project_root

    try:
        root = project_root()
    except (OSError, ValueError, RuntimeError):
        root = None
    query = args.word.casefold()
    rows = []
    for name in names(root):
        entry = _index()["pictures"].get(name, {})
        words = [*entry.get("en", ()), *entry.get("fr", ())]
        if any(query in text.casefold() for text in (name, *words)):
            line = f"{name:16} {', '.join(entry.get('en', ['course picture']))}"
            if drawn(name, root):
                views = f"; views: {', '.join(entry['views'])}" if entry.get("views") else ""
                line += f"  [Manim drawing, parts: {', '.join(entry['parts']) or 'none'}{views}]"
            rows.append(line)
    print("\n".join(rows) or f"No picture for {args.word!r}. Add {COURSE_FOLDER / 'NAME.svg'} to the course.")
    return int(not rows)


def add_parsers(sub) -> None:
    p = sub.add_parser("pictures", help="list the pictures a scene can draw, such as car, ship or person")
    p.add_argument("word", nargs="?", default="", help="show only pictures matching this word")
    p.set_defaults(func=command)
