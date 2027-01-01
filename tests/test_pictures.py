import json
import re
from xml.etree import ElementTree

import numpy as np
import pytest

from course_kit import pictures
from course_kit.cli import main

INDEX = json.loads((pictures.FOLDER / "index.json").read_text(encoding="utf-8"))


def names(text, language="en"):
    return [m.name for m in pictures.mentions(text, language)]


def test_index_and_art_match():
    assert {p.stem for p in (pictures.FOLDER / "art").glob("*.svg")} == set(INDEX["pictures"])
    for name in INDEX["pictures"]:
        svg = pictures.path(name).read_text(encoding="utf-8")
        ElementTree.fromstring(svg)
        assert not re.search("<(mask|filter|use|image|text)|Gradient", svg), name  # Manim ignores these
    for language in ("en", "fr"):
        words = [w.casefold() for entry in INDEX["pictures"].values() for w in entry[language]]
        assert len(words) == len(set(words))


@pytest.mark.parametrize(
    ("text", "language", "expected"),
    [
        ("A car passes an airplane while a person watches.", "en", ["car", "airplane", "person"]),
        ("Two Ships meet a police officer. The ship stops.", "en", ["ship", "police-officer"]),
        ("L’avion survole les voitures.", "fr", ["airplane", "car"]),
        ("The car, the ship, the robot and the drone.", "en", ["car", "ship", "robot"]),
        ("Its speed is 5 metres in 2 seconds.", "en", ["speed", "time"]),
        ("The speed of a car.", "en", ["car"]),
        ("A plane wave, a scarf, a decision tree and the training set.", "en", []),
    ],
)
def test_mentions(text, language, expected):
    assert names(text, language) == expected


def test_mention_keeps_the_written_word_and_position():
    text = "We wait for a train here."
    assert pictures.mentions(text) == [("train", "train", text.index("a train"))]


def test_course_pictures_and_unknown_names(tmp_path):
    own = tmp_path / pictures.COURSE_FOLDER
    own.mkdir(parents=True)
    for name in ("car", "glider"):
        (own / f"{name}.svg").write_text("<svg/>", encoding="utf-8")
    assert pictures.path("car", tmp_path) == own / "car.svg"
    assert pictures.path("glider", tmp_path) == own / "glider.svg"
    assert pictures.path("ship", tmp_path) == pictures.FOLDER / "art/ship.svg"
    with pytest.raises(ValueError, match="car"):
        pictures.path("automobile")
    with pytest.raises(ValueError, match="No picture"):
        pictures.path("../index")


def test_command(course_root, capsys):
    assert main(["pictures", "vessel"]) == 0
    assert capsys.readouterr().out.startswith("ship ")
    assert main(["pictures", "zzz"]) == 1


def test_guided_lesson_draws_what_it_names(tmp_path, monkeypatch):
    pytest.importorskip("manim")
    from manim import tempconfig

    from course_kit import lesson_builder

    draft = dict.fromkeys(lesson_builder.FIELDS, "Text") | {"alternative": "Other"}
    texts = ["A robot meets a person.", "It turns left.", "Then a ship leaves."]
    root = lesson_builder.create(draft | {"cues": [dict(text=t, pause=0.5) for t in texts]}, tmp_path)
    monkeypatch.setenv("COURSE_ROOT", str(root))
    scope = {}
    exec((root / "animations/part01.py").read_text(encoding="utf-8"), scope)
    drawn = []

    class Lesson(scope["GuidedLesson"]):
        def picture(self, name, **options):
            drawn.append((name, options["label"], round(self.now(), 1)))
            return super().picture(name, **options)

        def _module_files(self):
            return []

    with tempconfig({"dry_run": True, "quality": "low_quality", "media_dir": str(tmp_path / "media")}):
        Lesson().render()
    assert [d[:2] for d in drawn] == [("robot", "robot"), ("person", "person"), ("ship", "ship")]
    from course_kit.quality import layout_problems

    timing = json.loads(next((root / "build/timings").rglob("S01.json")).read_text(encoding="utf-8"))
    assert len(timing["cues"][0]["layout"][-1]["pictures"]) == 2 and layout_problems(timing) == []
    assert timing["cues"][0]["start"] < drawn[1][2] < timing["cues"][0]["end"]


def test_manim_drawings(course_root, tmp_path):
    pytest.importorskip("manim")
    from manim import RIGHT, VGroup

    from course_kit.video.drawings import DRAWINGS, VIEWS, travel

    views = {name: set(entry["views"]) for name, entry in INDEX["pictures"].items() if "views" in entry}
    assert {name: set(drawn) for name, drawn in VIEWS.items()} == views
    assert all(draw().parts for drawn in VIEWS.values() for draw in drawn.values())

    listed = {name: entry["parts"] for name, entry in INDEX["pictures"].items() if "parts" in entry}
    built = {name: draw() for name, draw in DRAWINGS.items()}
    assert {name: sorted(art.parts) for name, art in built.items()} == {n: sorted(p) for n, p in listed.items()}
    for name, art in built.items():
        family = art.get_family()
        assert all(piece in family for part in art.parts.values() for piece in part.family_members_with_points()), name

    car = VGroup(built["car"]).scale(0.5)
    wheel = built["car"].parts["wheels"][0]
    hub, spoke, radius = wheel[0].get_center(), wheel[2].get_center() - wheel[0].get_center(), wheel[0].width / 2
    move = travel(car, RIGHT * radius)  # one radius of travel turns a wheel by one radian, clockwise
    move.begin()
    move.finish()
    after = wheel[2].get_center() - wheel[0].get_center()
    assert wheel[0].get_center() == pytest.approx(hub + RIGHT * radius, abs=1e-3)
    angle = np.arctan2(after[1], after[0]) - np.arctan2(spoke[1], spoke[0])
    assert angle == pytest.approx(-1, abs=0.02)


def test_course_artwork_replaces_a_drawing(tmp_path):
    assert pictures.drawn("car", tmp_path) and not pictures.drawn("cat", tmp_path)
    own = tmp_path / pictures.COURSE_FOLDER / "car.svg"
    own.parent.mkdir(parents=True)
    own.write_text("<svg/>", encoding="utf-8")
    assert not pictures.drawn("car", tmp_path)
