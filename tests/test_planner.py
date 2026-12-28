"""Course plans from uploaded material. A stand-in replaces Copilot, so nothing is sent."""

import io
import json
import sys
import time
import zipfile

import pytest

planner = pytest.importorskip("course_kit.studio.planner")
from test_dashboard import page, studio  # noqa: E402, F401

PLAN = {
    "title": "Sensor fusion",
    "parts": [
        {
            "title": "Measuring",
            "summary": "What sensors report.",
            "chapters": [
                {
                    "title": "Noisy distances",
                    "objective": "Explain why two readings differ.",
                    "key_idea": "Every reading contains noise.",
                    "example": "A robot reads 10 m, then 14 m.",
                    "sources": ["sources/md/slides.pptx.md#Noise", "sources/md/invented.md"],
                },
                {"title": "Averaging", "objective": "Average readings.", "sources": ["sources/md/lab.ipynb.md"]},
            ],
        },
        {"title": "Combining", "chapters": [{"title": "Weights", "objective": "Weight two sensors."}]},
    ],
    "open_questions": ["Is calculus assumed?"],
}


def notebook():
    cells = [
        dict(cell_type="markdown", metadata={}, source=["# Averaging lab\n", "Take the mean."]),
        dict(cell_type="code", metadata={}, source=["mean = 12"], outputs=[], execution_count=1),
    ]
    return json.dumps(dict(cells=cells, metadata={}, nbformat=4, nbformat_minor=5)).encode()


def slides():
    pptx = pytest.importorskip("pptx")
    deck = pptx.Presentation()
    slide = deck.slides.add_slide(deck.slide_layouts[1])
    slide.shapes.title.text = "Noise"
    slide.placeholders[1].text = "Two GPS readings differ by 4 m."
    out = io.BytesIO()
    deck.save(out)
    return out.getvalue()


def archive():
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        z.writestr("data/readings.csv", "t,x\n0,10\n1,14\n")
    return out.getvalue()


@pytest.fixture
def agent(monkeypatch):
    """Replace the agent with a script that sees the approved folder. Returns a setter for its code."""
    code = {"run": f"print({json.dumps(PLAN)!r})"}
    monkeypatch.setattr(planner, "copilot_ready", lambda: True)
    monkeypatch.setattr(planner, "copilot_command", lambda folder: [sys.executable, "-c", code["run"]])
    return lambda text: code.update(run=text)


def wait(plans, key):
    for _ in range(500):
        info = plans.action("material-status", {"id": key})
        if info["status"] != "running":
            return info
        time.sleep(0.02)
    raise AssertionError("The plan did not finish.")


def prepared(plans, files=None):
    key = plans.action("material-new", {})["id"]
    for name, content in (files or {"lab.ipynb": notebook()}).items():
        plans.upload(key, name, content)
    return key, plans.action("material-read", {"id": key})


def start(plans, key, info, **options):
    return plans.action("material-plan", {"id": key, "approval": info["digest"], "options": options})


def test_reads_slides_notebooks_and_archives_locally(tmp_path):
    plans = planner.Planner(tmp_path)
    key, info = prepared(plans, {"slides.pptx": slides(), "lab.ipynb": notebook(), "extra.zip": archive()})
    kinds = {f["name"]: f["kind"] for f in info["files"]}
    assert kinds == {
        "slides.pptx": "converted",
        "lab.ipynb": "notebook",
        "extra.zip": "archive",
        "extra.zip/data/readings.csv": "table",
    }
    text = (plans.root / key / "sources/md/slides.pptx.md").read_text(encoding="utf-8")
    assert "Two GPS readings differ by 4 m." in text
    assert info["readable"] and info["status"] == "files"


def test_upload_names_stay_inside_the_folder(tmp_path):
    plans = planner.Planner(tmp_path)
    key = plans.action("material-new", {})["id"]
    assert plans.upload(key, "../../notes.md", b"# A")["name"] == "notes.md"
    assert plans.upload(key, "C:\\x\\notes.md", b"# B")["name"] == "notes (2).md"
    for name in ("run.exe", ".env", "lecture.mp4", ""):
        with pytest.raises(ValueError):
            plans.upload(key, name, b"x")
    for bad in ("../" + key, "0" * 32, None):
        with pytest.raises(ValueError, match="no longer available"):
            plans.action("material-status", {"id": bad})


def test_sends_only_the_approved_files(tmp_path, agent):
    plans = planner.Planner(tmp_path)
    key, old = prepared(plans, {"lab.ipynb": notebook(), "grades.csv": b"name,grade\nAda,5\n"})
    plans.action("material-remove", {"id": key, "name": "grades.csv"})
    with pytest.raises(ValueError, match="files changed"):
        start(plans, key, old)
    info = plans.action("material-read", {"id": key})
    with pytest.raises(ValueError, match="files changed"):
        start(plans, key, old)
    assert not [p for p in (plans.root / key).rglob("*") if "grades" in p.name]
    start(plans, key, info, audience="Engineers $x", notes="Skip history")
    assert wait(plans, key)["status"] == "planned"
    prompt = (plans.root / key / "plan/prompt.md").read_text(encoding="utf-8")
    assert "Engineers $x" in prompt and "Skip history" in prompt


def test_agent_can_only_read(tmp_path):
    command = planner.copilot_command(tmp_path)
    assert "--available-tools=view,grep,glob" in command
    assert {"--deny-tool=write", "--deny-tool=shell", "--no-custom-instructions"} <= set(command)
    assert not [c for c in command if c.startswith("--allow-all")]


def test_plan_keeps_known_sources_and_becomes_a_course(tmp_path, agent):
    plans = planner.Planner(tmp_path)
    key, info = prepared(plans, {"slides.pptx": slides(), "lab.ipynb": notebook()})
    # Real replies can open with a remark, use a fence and repeat the file name as a section.
    reply = json.dumps(PLAN).replace("lab.ipynb.md", "lab.ipynb.md#lab.ipynb")
    agent(f"print({('I read {all} files.' + chr(10) + '```json' + chr(10) + reply + chr(10) + '```')!r})")
    start(plans, key, info)
    plan = wait(plans, key)["plan"]
    assert [c["sources"] for c in plan["parts"][0]["chapters"]] == [["slides.pptx#Noise"], ["lab.ipynb"]]
    # The teacher's edits pass through the same check without losing sources.
    plan["parts"][0]["chapters"][0]["title"] = "Why readings differ"
    plans.action("material-edit", {"id": key, "plan": plan})
    course = plans.course(key, plans.action("material-status", {"id": key})["plan"])
    assert [(x["chapter"], x["title"]) for x in course["lessons"]] == [
        ("Measuring", "Why readings differ"),
        ("", "Averaging"),
        ("Combining", "Weights"),
    ]
    assert course["lessons"][0]["scenes"] == ["Every reading contains noise.", "A robot reads 10 m, then 14 m."]
    plan["parts"][1]["chapters"][0]["title"] = " "
    with pytest.raises(ValueError, match="title"):
        plans.course(key, plan)


@pytest.mark.parametrize(
    "code, message",
    [
        ("print('I could not decide.')", "without a usable plan"),
        ('print(\'{"title": "Empty", "parts": []}\')', "without a usable plan"),
        ("import sys; sys.exit('No authentication information found')", "copilot login"),
        ("import sys; sys.exit('quota exceeded')", "quota exceeded"),
    ],
)
def test_failures_explain_the_next_step_and_can_be_retried(tmp_path, agent, code, message):
    plans = planner.Planner(tmp_path)
    key, info = prepared(plans)
    agent(code)
    start(plans, key, info)
    failed = wait(plans, key)
    assert failed["status"] == "failed" and message in failed["message"]
    agent(f"print({json.dumps(PLAN)!r})")
    start(plans, key, failed)
    assert wait(plans, key)["status"] == "planned"


def test_cancel_and_restart(tmp_path, agent):
    plans = planner.Planner(tmp_path)
    key, info = prepared(plans)
    agent("import time; time.sleep(60)")
    assert start(plans, key, info)["status"] == "running"
    with pytest.raises(ValueError, match="still working"):
        plans.action("material-discard", {"id": key})
    # A second Studio process sees an interrupted plan, not one that runs forever.
    assert planner.Planner(tmp_path).action("material-status", {"id": key})["status"] == "interrupted"
    began = time.monotonic()
    assert plans.action("material-cancel", {"id": key})["status"] == "cancelled"
    assert time.monotonic() - began < 5 and not plans.running


def test_material_to_course_in_the_browser(page, studio, agent):  # noqa: F811
    _, ws = studio
    page.get_by_text("＋ Create from my material").click()
    send = page.get_by_role("button", name="Send to Copilot and suggest a plan")
    assert send.is_disabled()
    page.get_by_label("Course material").set_input_files(
        [
            dict(name="slides.pptx", mimeType="application/octet-stream", buffer=slides()),
            dict(name="lab.ipynb", mimeType="application/json", buffer=notebook()),
            dict(name="talk.mp4", mimeType="video/mp4", buffer=b"x"),
        ]
    )
    page.get_by_text("talk.mp4: use slides", exact=False).wait_for()
    page.get_by_text("Notebook · ", exact=False).wait_for()
    page.get_by_label("Who is the course for?", exact=False).fill("Beginners")
    send.click()
    page.get_by_role("heading", name="Review the plan").wait_for(timeout=15000)
    page.get_by_text("Is calculus assumed?").wait_for()
    page.get_by_text("From slides.pptx · Noise").wait_for()
    page.get_by_role("button", name="Move lesson 2 down").click()
    page.get_by_label("Lesson 1", exact=True).fill("Why readings differ")
    # Leaving at once and reopening keeps the edits.
    page.get_by_text("← My courses").click()
    page.get_by_role("button", name="Sensor fusion · Ready to review").click()
    assert page.get_by_label("Lesson 1", exact=True).input_value() == "Why readings differ"
    page.reload()
    page.get_by_role("button", name="Create course").click()
    page.get_by_text("LESSON 1 OF 3").wait_for()
    assert page.get_by_label("Lesson title").input_value() == "Why readings differ"
    page.get_by_role("button", name="2. Averaging").click()
    assert page.get_by_label("Chapter heading", exact=False).input_value() == "Combining"
    folder = ws.parent / "Studio" / "material"
    assert len(list(folder.iterdir())) == 1
    page.get_by_text("← My courses").click()
    page.on("dialog", lambda d: d.accept())
    page.get_by_role("button", name="Delete Sensor fusion").click()
    page.get_by_role("heading", name="Sensor fusion").wait_for(state="detached")
    assert not list(folder.iterdir())
