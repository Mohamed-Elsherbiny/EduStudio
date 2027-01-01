import pytest

from course_kit.quality import inspect


def test_layout_evidence():
    text = dict(box=[-0.1, 0.85, 0.7, 0.95], size=12, color="#111111")
    sample = dict(time=1.5, objects=[text, text], captions=[0, 0.86, 1, 1], background="#000000")
    cue = dict(cue="c01", start=1, end=2, text="four words per second", audio_duration_s=1.3, layout=[sample, sample])
    timing = {"cues": [cue]}
    issues = inspect(timing, {"c01/overlap/0,1": "Intentional crossfade"})
    assert {i["issue"] for i in issues} == {
        "clipping",
        "pace",
        "speech",
        "overlap",
        "captions",
        "small_type",
        "contrast",
    }
    waived = [i for i in issues if i["exception"]]
    assert len(waived) == 1 and waived[0]["seconds"] == 1.5
    with pytest.raises(ValueError):
        inspect(timing, {"c01/overlap/0,1": ""})
    cue.pop("layout")
    assert "unmeasured" in [i["issue"] for i in inspect(timing)]


def test_review_limits_and_presets(course_root, monkeypatch):
    import json
    from unittest.mock import Mock

    from course_kit.factory import teaching
    from course_kit.registry import load_part

    chapter = load_part("demo").chapter("D01")

    def audit(root, chapter):
        path = root / "build/quality/demo/D01/frame.png"
        path.write_bytes(b"fixture")
        return {"frames": [{"file": "frame.png"}], "findings": [{"issue": "clipping"}]}

    monkeypatch.setattr(teaching, "audit", audit)
    client = Mock()
    monkeypatch.setattr(teaching, "HTTPConnection", client)
    monkeypatch.setattr(teaching, "HTTPSConnection", client)
    response = client.return_value.getresponse.return_value
    response.status = 200
    response.read.return_value = json.dumps(
        {"choices": [{"message": {"content": "Check the 3 m label against 2 m."}}], "usage": {"total_tokens": 25}}
    )
    a = teaching.review(course_root, chapter, "local", "vision")
    assert json.loads(a.read_text())["usage"]["total_tokens"] == 25
    args = (course_root, chapter, "compatible", "vision", "https://example.org/v1/chat/completions")
    with pytest.raises(ValueError):
        teaching.review(*args, rounds=2, ceiling=10, budget=5)
    b = teaching.review(*args, rounds=2, ceiling=10, budget=10)
    assert "3 m" in json.loads(b.read_text())["advice"]
    response.status = 403
    with pytest.raises(teaching.StepFailed):
        teaching.review(*args, rounds=3, ceiling=10, budget=20)
    assert json.loads((b.parent / "review-3.json").read_text())["status"] == "failed"


def test_caption_boundary_matches_storyboard():
    from course_kit.quality import caption_bounds, geometry
    from course_kit.storyboard import DEFAULT_STYLE

    text = dict(box=[0.1, 0.8, 0.4, 930.5 / 1080], size=20, color="#ffffff")
    assert caption_bounds() == caption_bounds(DEFAULT_STYLE) == [0, 930 / 1080, 1, 1]
    assert list(geometry([text], "#000000")) == [("captions", "0")]
    text["box"][3] = 930 / 1080
    assert not list(geometry([text], "#000000"))
    assert caption_bounds({"canvas": [100, 200], "captions": [5, 150, 90, 40]}) == [0.05, 0.75, 0.95, 0.95]


def test_layout_problems_name_what_a_viewer_sees():
    from course_kit.quality import geometry, layout_problems

    def label(text, x):
        return dict(box=[x, 0.4, x + 0.2, 0.5], size=24, color="#ffffff", text=text)

    def sample(time, objects, strokes=()):
        return dict(time=time, objects=objects, strokes=strokes, captions=[0, 0.86, 1, 1], background="#000000")

    craft = label("craft", 0.1)
    through, beside, touching = [0.2, 0.3, 0.2, 0.6], [0.35, 0.3, 0.35, 0.6], [0.2, 0.2, 0.2, 0.405]
    assert list(geometry([craft], "#000000", strokes=[through])) == [("crossed", "0")]
    assert not list(geometry([craft], "#000000", strokes=[beside, touching]))

    clean = sample(3, [craft])
    fade = [sample(t, [craft, label("old", 0.15)]) for t in (1, 1.35)]
    held = sample(9, [craft, label("ECEF", 0.15)], [through])
    timing = {"cues": [dict(cue="c01", layout=[*fade, clean]), dict(cue="c02", layout=[clean, held])]}
    assert layout_problems(timing) == [
        'c02, 9.0 s: a line or arrow runs through "craft"',
        'c02, 9.0 s: a line or arrow runs through "ECEF"',
        'c02, 9.0 s: "craft" and "ECEF" overlap',
    ]
    waived = {"c02/crossed/0": "Axis label", "c02/crossed/1": "Axis label", "c02/overlap/0,1": "Intended"}
    assert layout_problems(timing, waived) == []


def test_text_on_a_picture_is_covered_unless_it_is_its_label():
    from course_kit.quality import geometry

    text = dict(box=[0.1, 0.4, 0.5, 0.5], size=24, color="#ffffff")
    ship = dict(id=1, outline=[[0.4, 0.3], [0.8, 0.3], [0.9, 0.4], [0.8, 0.45], [0.4, 0.45]])
    assert list(geometry([text], "#000000", pictures=[ship])) == [("covered", "0")]
    assert not list(geometry([text | {"picture": 1}], "#000000", pictures=[ship]))
    above = dict(id=2, outline=[[0.1, 0.1], [0.5, 0.1], [0.5, 0.4], [0.1, 0.4]])
    corner = dict(id=3, outline=[[0.5, 0.2], [0.9, 0.5], [0.5, 0.9]])
    assert not list(geometry([text], "#000000", pictures=[above, corner]))


def test_strokes_skip_axes():
    pytest.importorskip("manim")
    from types import SimpleNamespace

    from manim import LEFT, RIGHT, Arrow, Axes, DashedLine, VGroup

    from course_kit.quality import strokes

    camera = SimpleNamespace(frame_width=14, frame_height=8)
    scene = SimpleNamespace(
        camera=camera, mobjects=[Axes(), VGroup(Arrow(LEFT, RIGHT, buff=0), DashedLine(LEFT, RIGHT))]
    )
    assert strokes(scene) == [pytest.approx([6 / 14, 0.5, 8 / 14, 0.5], abs=1e-4)] * 2
