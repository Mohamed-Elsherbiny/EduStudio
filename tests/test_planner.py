"""Course plans and lessons from uploaded material. Stand-ins replace every model, so nothing is sent."""

import io
import json
import sys
import threading
import time
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

planner = pytest.importorskip("course_kit.studio.planner")
from test_dashboard import page, studio  # noqa: E402, F401

from course_kit.studio import writers  # noqa: E402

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


LESSON = {
    "scenes": ["Scene one.", "Scene two."],
    "question": "What is the mean of 10 m and 14 m?",
    "answer": "12 m",
    "alternative": "24 m",
    "feedback": "Add the readings and divide by two.",
}
# Stands in for Copilot: replies with a lesson that names the planned title from its prompt file.
WRITE = f"""
import json, re, sys
title = json.loads(re.search(r"The planned lesson:\\n\\n(\\{{.*?\\n\\}})", open(sys.argv[1]).read(), re.S)[1])["title"]
lesson = {LESSON!r}
lesson["scenes"] = [title + ": scene one.", "Scene two."]
print(json.dumps(lesson))
"""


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
    monkeypatch.setattr(writers, "copilot_ready", lambda: True)
    monkeypatch.setattr(writers, "copilot_command", lambda folder, prompt: [sys.executable, "-c", code["run"], prompt])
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
    prompt = (plans.root / key / "plan/plan.md").read_text(encoding="utf-8")
    assert "Engineers $x" in prompt and "Skip history" in prompt


def test_agent_can_only_read(tmp_path):
    command = writers.copilot_command(tmp_path, "plan/plan.md")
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
    agent(WRITE)
    page.get_by_role("radio", name="Quick lessons").check()
    page.get_by_role("button", name="Write the lessons").click()
    page.get_by_role("heading", name="Review the course").wait_for(timeout=15000)
    assert page.get_by_role("button", name="again", exact=False).count() >= 3
    page.get_by_role("button", name="Create course").click()
    page.get_by_text("LESSON 1 OF 3").wait_for()
    assert page.get_by_label("Lesson title").input_value() == "Why readings differ"
    page.get_by_role("button", name="2. Averaging").click()
    assert page.get_by_label("Chapter heading", exact=False).input_value() == "Combining"
    assert page.get_by_role("textbox", name="Scene 1", exact=True).input_value() == "Averaging: scene one."
    assert page.get_by_label("Correct answer").input_value() == "12 m"
    folder = ws.parent / "Studio" / "material"
    assert len(list(folder.iterdir())) == 1
    page.get_by_text("← My courses").click()
    page.on("dialog", lambda d: d.accept())
    page.get_by_role("button", name="Delete Sensor fusion").click()
    page.get_by_role("heading", name="Sensor fusion").wait_for(state="detached")
    assert not list(folder.iterdir())


def planned(plans, agent, files=None):
    key, info = prepared(plans, files)
    start(plans, key, info)
    return key, wait(plans, key)


def write(plans, key, info, **extra):
    options = extra.pop("options", {})
    data = dict(id=key, approval=info["digest"], options=options, plan=info["plan"], **extra)
    return plans.action("material-write", data)


def test_writes_every_lesson_and_keeps_finished_ones(tmp_path, agent):
    plans = planner.Planner(tmp_path)
    key, info = planned(plans, agent)
    assert info["lessons"] == ["waiting"] * 3
    # The second lesson comes back unusable. The others are kept.
    agent(WRITE.replace("print(", "title == 'Averaging' and sys.exit(print('Sorry.')) or print("))
    write(plans, key, info)
    info = wait(plans, key)
    assert info["lessons"] == ["written", "failed", "written"] and "1 of 3" in info["message"]
    # Only the missing lesson is requested again.
    agent(WRITE.replace("lesson = ", "assert title == 'Averaging', title\nlesson = "))
    write(plans, key, info)
    info = wait(plans, key)
    assert info["lessons"] == ["written"] * 3 and not info["message"]
    # Editing a planned lesson retires its text. Moving it does not.
    info["plan"]["parts"][0]["chapters"].reverse()
    info["plan"]["parts"][0]["chapters"][0]["objective"] = "Compute a mean."
    info = plans.action("material-edit", {"id": key, "plan": info["plan"]})
    assert info["lessons"] == ["waiting", "written", "written"]
    course = plans.course(key, info["plan"])
    assert course["lessons"][1]["answer"] == "12 m" and course["lessons"][0]["answer"] == ""


def test_wrong_calculation_is_corrected_once_then_shown_to_the_teacher(tmp_path, agent):
    plans = planner.Planner(tmp_path)
    key, info = planned(plans, agent)
    wrong = "lesson['feedback'] = '10 + 14 = 25, so half is 12.'"
    agent(
        WRITE.replace(
            "print(",
            f"""prompt = open(sys.argv[1]).read()
if title == 'Averaging' or (title == 'Weights' and 'should be 24' not in prompt): {wrong}
print(""",
        )
    )
    write(plans, key, info)
    info = wait(plans, key)
    assert info["lessons"] == ["written"] * 3
    assert [t["doubts"] for t in info["texts"]] == [[], ["Calculation: 10 + 14 = 25 should be 24."], []]


def test_stopping_or_losing_access_keeps_written_lessons(tmp_path, agent):
    plans = planner.Planner(tmp_path)
    key, info = planned(plans, agent)
    agent(WRITE.replace("lesson = ", "import time; title == 'Averaging' and time.sleep(60)\nlesson = "))
    write(plans, key, info)
    for _ in range(500):
        if plans.action("material-status", {"id": key})["lessons"][:2] == ["written", "writing"]:
            break
        time.sleep(0.02)
    info = plans.action("material-cancel", {"id": key})
    assert info["status"] == "planned" and info["lessons"] == ["written", "waiting", "waiting"]
    # A sign-in problem ends the run instead of failing each lesson in turn.
    agent("import sys; sys.exit('No authentication information found')")
    write(plans, key, info)
    info = wait(plans, key)
    assert "copilot login" in info["message"] and info["lessons"] == ["written", "waiting", "waiting"]


def test_long_scenes_are_split_not_cut():
    long = "This sentence is repeated to pass the limit of one scene. " * 8
    lesson = planner.check_lesson({**LESSON, "scenes": [long, "End."]})
    assert " ".join(lesson["scenes"]) == long.strip() + " End."
    assert all(len(s) <= 300 and s.endswith(".") for s in lesson["scenes"])
    for change in ({"answer": "24 M"}, {"question": ""}, {"scenes": ["Only one."]}, {"scenes": "text"}):
        with pytest.raises(ValueError):
            planner.check_lesson({**LESSON, **change})


def test_local_excerpts_cover_every_section_and_the_named_passage():
    text = "\n".join(f"# Part {i}\n" + f"fact{i} " * 200 for i in range(6)) + "\n## Detail\ndeep"
    short = planner.condense(text, 1800)
    assert len(short) < 2000 and all(f"fact{i}" in short for i in range(6))
    assert planner.passage(text, "Part 5").startswith("# Part 5") and "deep" in planner.passage(text, "part 5")
    assert "fact4" not in planner.passage(text, "Part 5")
    assert planner.passage(text, "Unknown") == text


@pytest.fixture
def server():
    """A local model server speaking both protocols. Records requests and replies with ``texts`` in turn."""
    state = dict(texts=[json.dumps(PLAN)], requests=[], hold=threading.Event())

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            state["requests"].append((self.path, body))
            self.send_response(200)
            self.end_headers()
            text = state["texts"].pop(0)
            if text is None:
                state["hold"].wait(20)
                return
            for piece in (text[:20], text[20:]):
                if self.path == "/api/chat":
                    line = json.dumps(dict(message=dict(content=piece))) + "\n"
                else:
                    line = "data: " + json.dumps(dict(choices=[dict(delta=dict(content=piece))])) + "\n\n"
                self.wfile.write(line.encode())
            self.wfile.write(b"" if self.path == "/api/chat" else b"data: [DONE]\n\n")

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as http:
        thread = threading.Thread(target=http.serve_forever, daemon=True)
        thread.start()
        state["url"] = f"http://127.0.0.1:{http.server_port}"
        yield state
        state["hold"].set()
        http.shutdown()


@pytest.mark.parametrize("provider", ["ollama", "server"])
def test_open_models_plan_and_write_from_the_material(tmp_path, monkeypatch, server, provider):
    monkeypatch.setattr(writers, "OLLAMA", server["url"] + "/api/chat")
    monkeypatch.setattr(writers, "copilot_command", lambda *_: pytest.fail("Copilot must not be used"))
    options = dict(provider=provider, model="open-model", endpoint=server["url"] + "/v1")
    plans = planner.Planner(tmp_path)
    key, info = prepared(plans, {"slides.pptx": slides(), "lab.ipynb": notebook()})
    start(plans, key, info, **options)
    info = wait(plans, key)
    assert info["status"] == "planned", info["message"]
    assert info["coverage"]["used"] == info["coverage"]["total"]
    server["texts"] = [json.dumps(LESSON)] * 3
    write(plans, key, info, options=options)
    assert wait(plans, key)["lessons"] == ["written"] * 3
    path, body = server["requests"][0]
    prompt = body["messages"][0]["content"]
    assert "Two GPS readings differ by 4 m." in prompt and "Take the mean." in prompt
    # The second lesson names the notebook, so only that file is sent.
    lesson = server["requests"][2][1]["messages"][0]["content"]
    assert "Take the mean." in lesson and "Two GPS readings" not in lesson
    if provider == "ollama":
        assert path == "/api/chat" and body["options"]["num_ctx"] == writers.CONTEXT_TOKENS and body["format"]
    else:
        assert path == "/v1/chat/completions" and body["response_format"]["type"] == "json_schema"


def test_local_model_can_be_stopped_and_never_leaves_the_computer(tmp_path, monkeypatch, server):
    monkeypatch.setattr(writers, "OLLAMA", server["url"] + "/api/chat")
    server["texts"] = [None]
    plans = planner.Planner(tmp_path)
    key, info = prepared(plans)
    for endpoint in ("https://example.org/v1", "http://example.org/v1", "http://127.0.0.1.example.org", "file:///x"):
        with pytest.raises(ValueError, match="on this computer"):
            start(plans, key, info, provider="server", model="m", endpoint=endpoint)
    with pytest.raises(ValueError, match="cloud"):
        start(plans, key, info, provider="ollama", model="big:cloud")
    start(plans, key, info, provider="ollama", model="m")
    while not server["requests"]:
        time.sleep(0.02)
    began = time.monotonic()
    assert plans.action("material-cancel", {"id": key})["status"] == "cancelled"
    assert time.monotonic() - began < 4
    monkeypatch.setattr(writers, "OLLAMA", "http://127.0.0.1:9/api/chat")
    start(plans, key, info, provider="ollama", model="m")
    assert "Cannot reach Ollama" in wait(plans, key)["message"]
