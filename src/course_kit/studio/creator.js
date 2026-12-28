"use strict";
const $ = (id) => document.getElementById(id);
const fields = [
  "title",
  "goal",
  "question",
  "answer",
  "alternative",
  "feedback",
];
const sections = [...document.querySelectorAll("section")];
const steps = [...document.querySelectorAll("nav button")];
let exerciseDirty = false;
let page = 0,
  index = 0,
  lines = [""],
  dirty = false,
  sample = "";
function node(tag, text) {
  const n = document.createElement(tag);
  n.textContent = text;
  return n;
}
function button(text, action) {
  const b = node("button", text);
  b.onclick = action;
  return b;
}
let invalidField;
function error(msg = "") {
  if (invalidField) {
    invalidField.removeAttribute("aria-invalid");
    invalidField.removeAttribute("aria-describedby");
    invalidField = null;
    $("spaces").after($("error"));
  }
  $("error").hidden = !msg;
  $("error").textContent = msg;
  if (msg) $("error").scrollIntoView({ block: "center" });
}
async function request(path, data = {}) {
  const res = await fetch("/" + path, {
    method: "POST",
    headers: {
      "X-Studio": document.querySelector("meta[name=studio]").content,
    },
    body: data instanceof File ? data : JSON.stringify(data),
  });
  if (!res.ok)
    throw Error(
      "Reconnect to Studio and reload this page. Save your draft first.",
    );
  const result = await res.json();
  if (result.error) throw Error(result.error);
  return result;
}
async function run(msg, work) {
  error();
  $("editor").inert = true;
  $("message").textContent = msg;
  try {
    await work();
  } catch (e) {
    error(e.message);
  } finally {
    $("editor").inert = false;
    $("message").textContent = "";
  }
}
function draft() {
  const data = Object.fromEntries(fields.map((k) => [k, $(k).value.trim()]));
  data.cues = lines.map((text) => ({ text: text.trim(), pause: 0.5 }));
  return data;
}
function change() {
  dirty = true;
  $("status").textContent = "Unsaved draft";
  $("result").hidden = true;
  $("checked").checked = false;
  error();
  preview();
}
function practice(container, d) {
  const reply = node("p", "");
  reply.setAttribute("role", "status");
  container.append(node("h3", d.question));
  for (const a of [d.answer, d.alternative].sort().filter(Boolean)) {
    container.append(
      button(
        a,
        () =>
          (reply.textContent =
            a === d.answer ? "Correct. " + d.feedback : "Try again."),
      ),
    );
  }
  container.append(reply);
}

function review(d) {
  const summaries = [
    ["Lesson", d.title],
    ["Scenes", lines.length + (lines.length === 1 ? " scene · " : " scenes · ") + $("time").textContent],
    ["Practice", d.question],
  ];
  $("review").replaceChildren(...summaries.map(([name, value], i) => {
    const item = button("", () => show(i));
    item.append(node("strong", name), node("span", value), node("span", "Edit"));
    item.setAttribute("aria-label", "Edit " + name + " · " + value);
    return item;
  }));
}

let position = 0;
function readScene() {
  const reading = $("reading");
  const quiz = position === lines.length;
  reading.replaceChildren();
  if (quiz) {
    practice(reading, draft());
  } else {
    reading.append(
      node("small", "SCENE " + (position + 1) + " / " + lines.length),
      node("p", lines[position]),
    );
  }
  $("earlier").disabled = position === 0;
  $("later").textContent = quiz ? "Finish" :
    position === lines.length - 1 ? "Try practice" : "Next scene";
  $("reader").scrollTop = 0;
}
$("rehearse").onclick = () => {
  if (!validate(3)) return;
  $("audio").pause();
  const d = draft();
  $("readerTitle").textContent = d.title;
  $("readerGoal").textContent = d.goal;
  position = 0;
  readScene();
  $("reader").showModal();
};
$("closeReader").onclick = () => $("reader").close();
$("earlier").onclick = () => {
  position--;
  readScene();
};
$("later").onclick = () => {
  if (position === lines.length) return $("reader").close();
  position++;
  readScene();
};

function preview() {
  const d = draft();
  $("heading").textContent = d.title || "Your lesson title";
  $("line").textContent =
    lines[index] || d.goal || "Your narration will appear here.";
  $("count").textContent = "SCENE " + (index + 1) + " / " + lines.length;
  $("prev").disabled = index === 0;
  $("forward").disabled = index === lines.length - 1;
  const words = lines.join(" ").match(/\S+/g) || [];
  $("time").textContent =
    words.length + " words · ~" + Math.ceil(words.length / 2.15) + " sec";
  if (page === 3) review(d);
  const notes = $("notes").value.split(/\n/).map((s) => s.trim()).filter(Boolean);
  const long = notes.findIndex((s) => s.length > 300);
  $("noteCount").textContent = long >= 0
    ? "Shorten passage " + (long + 1) + " to 300 characters or fewer."
    : notes.length + " of 12 scenes · " +
      (notes.length > 12 ? "Keep up to 12 passages." : "Use one line per scene, up to 300 characters.");
  $("scenes").querySelectorAll("label").forEach((label, i) => {
    label.classList.toggle("selected", index === i);
  });
  const nums = (s) => (s.match(/\d+(?:[.,]\d+)?/g) || []).join("|");
  $("verify").hidden =
    !nums(d.answer) || nums(d.answer) !== nums(d.alternative);
  updateProgress(d);
  $("quiz").replaceChildren();
  if (page >= 2 && d.question) {
    practice($("quiz"), d);
  }
  $("speech").hidden = !$("video").checked;
  $("audio").hidden =
    sample !== JSON.stringify([$("voice").value, d.cues[0].text]);
  if ($("audio").hidden || $("speech").hidden || page !== 3) $("audio").pause();
}
function scenes() {
  $("scenes").replaceChildren();
  lines.forEach((text, i) => {
    const label = node("label", "Scene " + (i + 1)),
      area = node("textarea", "");
    area.rows = 3;
    area.maxLength = 300;
    area.value = text;
    label.append(area);
    const count = node("span", text.length + " / 300"),
      row = node("div", "");
    row.className = "row";
    area.onfocus = () => {
      index = i;
      preview();
    };
    area.oninput = () => {
      lines[i] = area.value;
      count.textContent = area.value.length + " / 300";
      change();
    };
    row.append(count);
    function move(j) {
      [lines[i], lines[j]] = [lines[j], lines[i]];
      index = j;
      scenes();
      change();
    }
    if (i) row.append(button("Move up", () => move(i - 1)));
    if (i + 1 < lines.length)
      row.append(button("Move down", () => move(i + 1)));
    if (lines.length > 1)
      row.append(
        button("Remove", () => {
          if (lines[i] && !confirm("Remove this scene?")) return;
          lines.splice(i, 1);
          index = Math.min(i, lines.length - 1);
          scenes();
          change();
        }),
      );
    $("scenes").append(label, row);
  });
  $("add").disabled = lines.length >= 12;
}
function show(i) {
  page = i;
  error();
  sections.forEach((s, j) => {
    s.hidden = i !== j;
    steps[j].setAttribute("aria-current", i === j ? "step" : "false");
  });
  sections[i].querySelector("h1").tabIndex = -1;
  sections[i].querySelector("h1").focus({ preventScroll: true });
  $("back").disabled = !page;
  $("next").textContent = [
    "Continue to scenes →",
    "Continue to practice →",
    "Review export →",
    "Create lesson website",
  ][page];
  preview();
  window.scrollTo(0, 0);
}
// Navigation, the progress summary and submission share the same checks.
function lessonChecks(d) {
  const missing = (id, message) => ({ field: $(id), message });
  const scene = lines.findIndex(text => !text.trim() || text.length > 300);
  const setup = !d.title ? missing("title", "Give your lesson a title.")
    : !d.goal ? missing("goal", "Describe what learners will be able to do.") : null;
  const narration = scene < 0 ? null : {
    field: $("scenes").querySelectorAll("textarea")[scene],
    message: "Write 1–300 characters in scene " + (scene + 1) + " or remove it if unused.",
  };
  const practice = !d.question ? missing("question", "Write a practice question.")
    : !d.answer ? missing("answer", "Enter the correct answer.")
    : !d.alternative ? missing("alternative", "Add an incorrect answer.")
    : d.answer.toLowerCase() === d.alternative.toLowerCase()
      ? missing("alternative", "Write two different answer choices.")
    : !d.feedback ? missing("feedback", "Explain why the correct answer works.")
    : !$("verify").hidden && !$("checked").checked
      ? missing("checked", "Confirm that the choices have different meanings.") : null;
  return [setup, narration, practice];
}

function updateProgress(d) {
  const checks = lessonChecks(d);
  const next = checks.findIndex(Boolean);
  const summary = checks.filter(check => !check).length + " of 3 parts complete";
  if ($("lessonProgress").textContent !== summary) $("lessonProgress").textContent = summary;
  checks.forEach((issue, i) => {
    steps[i].classList.toggle("complete", !issue);
    steps[i].setAttribute("aria-label", steps[i].textContent + (issue ? ", incomplete" : ", complete"));
  });
  $("nextTask").textContent = next < 0
    ? "Export a lesson website or add this lesson to an offline course."
    : checks[next].message;
  $("resumeTask").textContent = next < 0 ? "Review export" : "Go to " + ["lesson", "scenes", "practice"][next];
  $("resumeTask").hidden = next < 0 && page === 3;
}
$("checked").onchange = () => {
  error();
  $("result").hidden = true;
  preview();
};
$("resumeTask").onclick = () => {
  const checks = lessonChecks(draft());
  const next = checks.findIndex(Boolean);
  if (next < 0) return show(3);
  show(next);
  checks[next].field.focus();
};

function validate(target) {
  const checks = lessonChecks(draft());
  const step = checks.findIndex(Boolean);
  if (step < 0 || step >= target) return true;
  show(step);
  const { field, message } = checks[step];
  invalidField = field;
  field.setAttribute("aria-invalid", "true");
  field.setAttribute("aria-describedby", "error");
  field.closest("label").after($("error"));
  field.focus();

  $("error").textContent = message;
  $("error").hidden = false;
  field.scrollIntoView({ block: "center" });
  return false;
}
function replace(d, notes = "") {
  if (
    !Array.isArray(d?.cues) ||
    !d.cues.length ||
    d.cues.length > 12 ||
    d.cues.some((c) => typeof c?.text !== "string" || c.text.length > 300) ||
    fields.some((k) => typeof d[k] !== "string" || d[k].length > 300) ||
    typeof notes !== "string" ||
    notes.length > 24000
  )
    throw Error(
      "Choose a Studio draft with 1–12 scenes of up to 300 characters each.",
    );
  if (
    dirty &&
    !confirm("Replace the current draft? Save a copy first if you need it.")
  )
    return;
  linkLesson(null);
  fields.forEach((k) => ($(k).value = d[k]));
  $("notes").value = notes;
  lines = d.cues.map((c) => c.text);
  index = 0;
  scenes();
  change();
  show(0);
  return true;
}
for (const k of [...fields, "notes"]) $(k).oninput = change;
steps.forEach(
  (b, i) =>
    (b.onclick = () => {
      if (i <= page || validate(i)) show(i);
    }),
);
$("back").onclick = () => show(page - 1);
$("example").onclick = () =>
  replace({
    title: "How far does a robot travel?",
    goal: "Calculate distance at a constant speed.",
    cues: [
      { text: "A robot moves at two metres per second." },
      {
        text: "After five seconds, it has travelled five groups of two metres.",
      },
      { text: "Multiply speed by time to get ten metres." },
    ],
    question: "How far will it go in six seconds?",
    answer: "12 m",
    alternative: "8 m",
    feedback: "Two metres per second times six seconds gives twelve metres.",
  });
$("add").onclick = () => {
  index = lines.push("") - 1;
  scenes();
  change();
  $("scenes").querySelector("label:last-of-type textarea").focus();
};
function followScene() {
  preview();
  if (page === 1 && window.matchMedia("(min-width: 821px)").matches)
    $("scenes").querySelector(".selected").scrollIntoView({ block: "nearest" });
}
$("prev").onclick = () => {
  index--;
  followScene();
};
$("forward").onclick = () => {
  index++;
  followScene();
};
$("pdf").onchange = () =>
  run("Reading the PDF locally…", async () => {
    const file = $("pdf").files[0];
    if (!file) return;
    if (file.size > 25 * 1024 ** 2) throw Error("Choose a PDF up to 25 MB.");
    if ($("notes").value && !confirm("Replace your notes with the PDF text?"))
      return;
    $("notes").value = (await request("pdf", file)).notes;
    change();
  });
$("split").onclick = () => {
  const parts = $("notes")
    .value.split(/\n/)
    .map((s) => s.trim())
    .filter(Boolean);
  if (!parts.length || parts.length > 12 || parts.some((s) => s.length > 300))
    return error(
      "Select 1–12 lines of notes. Keep each line within 300 characters.",
    );
  if (lines.some(Boolean) && !confirm("Replace your scenes with the notes?"))
    return;
  lines = parts;
  index = 0;
  scenes();
  change();
  if (validate(1)) show(1);
};
$("models").onclick = () =>
  run("Looking for local models…", async () => {
    const { models } = await request("models");
    $("model").replaceChildren(...models.map((m) => node("option", m)));
    $("outline").hidden = $("model").hidden = !models.length;
    if (!models.length)
      throw Error(
        "No local model found. Start Ollama or write the scenes yourself.",
      );
  });
$("outline").onclick = () =>
  run("Drafting locally…", async () => {
    const notes = $("notes").value;
    replace(
      await request("outline", { notes, model: $("model").value }),
      notes,
    );
  });
$("save").onclick = () => {
  const a = node("a", "");
  a.href = URL.createObjectURL(
    new Blob([JSON.stringify({ draft: draft(), notes: $("notes").value })], {
      type: "application/json",
    }),
  );
  a.download = "lesson-draft.json";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 30000);
  dirty = false;
  $("status").textContent = "Draft downloaded";
};
$("open").onclick = () => $("file").click();
$("file").onchange = () =>
  run("Opening draft…", async () => {
    const f = $("file").files[0];
    if (!f) return;
    $("file").value = "";
    if (f.size > 512000) throw Error("Choose a Studio draft under 500 KB.");
    let data;
    try {
      data = JSON.parse(await f.text());
    } catch {
      throw Error("Open a JSON file downloaded with Save draft.");
    }
    replace(data?.draft, data?.notes);
  });
window.onbeforeunload = (e) => {
  if (dirty || exerciseDirty || bookDirty) {
    e.preventDefault();
    e.returnValue = true;
  }
};
for (const k of ["video", "voice"])
  $(k).onchange = () => {
    $("result").hidden = true;
    preview();
  };
function payload() {
  return {
    draft: draft(),
    video: $("video").checked,
    voice: $("voice").value,
    checked: $("checked").checked,
    setup: $("setup").checked,
  };
}
$("listen").onclick = () =>
  run(
    "Preparing the first scene. First-time setup can take several minutes…",
    async () => {
      const data = payload();
      const { audio } = await request("preview", data);
      sample = JSON.stringify([data.voice, data.draft.cues[0].text]);
      $("audio").src = "data:audio/wav;base64," + audio;
      preview();
    },
  );
$("next").onclick = () => {
  if (!validate(Math.min(page + 1, 3))) return;
  if (page < 3) return show(page + 1);
  if ($("video").checked && $("audio").hidden)
    return error("Preview the selected voice before creating your video.");
  run(
    "Creating your project and packaging the lesson. Keep this tab open…",
    async () => {
      $("result").hidden = true;
      const { folder, files } = await request("generate", payload());
      $("folder").textContent = folder;
      $("downloads").replaceChildren();
      for (const [name, url] of Object.entries(files)) {
        const a = node(
          "a",
          name === "site.zip"
            ? "Download student website (.zip)"
            : "Download " + name,
        );
        a.href = url;
        a.download = name;
        $("downloads").append(a);
      }
      if (files["lesson.mp4"]) {
        const v = node("video", "");
        v.controls = true;
        v.src = files["lesson.mp4"];
        const track = node("track", "");
        track.kind = "captions";
        track.srclang = "en";
        track.src = files["lesson.vtt"];
        track.default = true;
        v.append(track);
        $("downloads").prepend(v);
      }
      $("result").hidden = false;
      $("result").scrollIntoView({ block: "center" });
    },
  );
};
run("Opening Studio…", async () => {
  const info = await request("info");
  if (info.dashboard) {
    const home = node("a", "← My courses");
    home.href = "/";
    document.querySelector("header").prepend(home);
  }
  $("status").textContent = info.edit ? "Local workspace" : "Read only";
  for (const c of info.courses) {
    const box = node("details", "");
    box.open = !info.edit;
    box.append(node("summary", c.title), node("p", c.folder));
    c.parts.forEach((p) => box.append(node("div", p)));
    $("library").append(box);
  }
  if (!info.edit) {
    $("library").append(
      node(
        "p",
        "Start with course-kit studio --edit to create a lesson. Use --course DIR to inspect a course.",
      ),
    );
    return;
  }
  if (info.courses.length)
    $("library").append(
      node(
        "p",
        "New lessons are saved separately. Select Courses & publishing to edit existing projects.",
      ),
    );
  info.voices.forEach((v) => $("voice").append(node("option", v)));
  $("spaces").hidden = false;
  $("editor").hidden = false;
  scenes();
  show(0);
  if (info.dashboard && location.hash === "#publish") {
    await switchSpace("courseSpace");
    $("advancedCourse").open = true;
    $("retryTools").focus();
  }
  const target = location.hash.match(/^#lesson=([a-f0-9]{32}):(\d+)$/);
  if (info.dashboard && target) {
    const { course } = await request("open", { id: target[1] });
    const lesson = course.lessons[Number(target[2])];
    if (!lesson) throw Error("Return to My courses and select a lesson.");
    replace({...lesson, cues: lesson.scenes.map(text => ({text}))});
    dirty = false;
    $("status").textContent = "Export copy · edits stay here";
  }
  if (info.dashboard && /^#guide=[a-f0-9]{32}$/.test(location.hash)) {
    const { course } = await request("open", { id: location.hash.slice(7) });
    book = course.lessons.map(l => courseLesson({...l, cues: l.scenes.map(text => ({text}))}));
    $("bookTitle").value = course.title;
    await switchSpace("courseSpace");
    renderBook("Export copy. Changes here do not update My courses.");
    $("bookExport").focus();
  }
});

const workspaces = { lessonSpace: "editor", exerciseSpace: "exercise", courseSpace: "courses" };
async function switchSpace(id) {
  error();
  $("audio").pause();
  for (const [key, pane] of Object.entries(workspaces)) {
    $(key).setAttribute("aria-pressed", String(key === id));
    $(pane).hidden = key !== id;
  }
  $("library").hidden = id !== "lessonSpace";
  if (id === "courseSpace") renderBook();
}
$("retryTools").onclick = async () => {
  $("spaces").inert = true;
  $("retryTools").hidden = true;
  await run("Opening course tools…", async () => {
    const { url } = await request("tools");
    $("courseFrame").src = url;
    $("courseFrame").hidden = false;
  });
  $("retryTools").hidden = !$("courseFrame").hidden;
  $("spaces").inert = false;
};
for (const id of Object.keys(workspaces)) $(id).onclick = () => switchSpace(id);

$("exercise").oninput = () => { exerciseDirty = true; };
$("exerciseDownload").onclick = () => {
  const [title, notes, prompt, solution] =
    ["exerciseTitle", "context", "promptText", "solution"].map(id => $(id).value.trim());
  if (!title || !prompt || !solution)
    return error("Add a title, question and worked solution before downloading.");
  error();
  const doc = document.implementation.createHTMLDocument(title);
  doc.documentElement.lang = "en";
  const viewport = node("meta", "");
  viewport.name = "viewport";
  viewport.content = "width=device-width, initial-scale=1";
  doc.head.prepend(viewport);
  const charset = node("meta", "");
  charset.setAttribute("charset", "utf-8");
  doc.head.prepend(charset);
  doc.head.append(node("style", "body{max-width:42rem;margin:3rem auto;padding:1rem;font:18px/1.6 system-ui;color:#192742;overflow-wrap:anywhere}p{white-space:pre-wrap}textarea{display:block;width:100%;font:inherit;margin:1rem 0}summary{cursor:pointer;color:#493db0}"));
  const label = node("label", "Your response (not saved)");
  const response = node("textarea", "");
  response.rows = 6;
  label.append(response);
  const reveal = node("details", "");
  reveal.append(node("summary", "Show worked solution"), node("p", solution));
  doc.body.append(node("h1", title), node("p", notes), node("h2", "Question"), node("p", prompt), label, reveal);
  const link = node("a", "");
  link.href = URL.createObjectURL(new Blob(["<!doctype html>", doc.documentElement.outerHTML], {type: "text/html"}));
  link.download = "exercise.html";
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 30000);
  exerciseDirty = false;
};

// Keep a separate collection of snapshots. Only allow public lesson fields through.
let book = [], selectedLesson = 0, bookDirty = false;
// Track the selected snapshot by identity so moves and title edits are independent.
let editingLesson = null;
function linkLesson(lesson) {
  editingLesson = lesson;
  $("sendLesson").textContent = lesson ? "Update lesson in course" : "Add to course";
  $("bookAdd").textContent = lesson ? "Update lesson in course" : "Add current lesson";
  $("lessonTarget").textContent = lesson
    ? "Editing “" + lesson.title + "”. Update the course to apply your changes."
    : "Combine lessons into a reading guide with practice questions.";
}
$("newLesson").onclick = () => {
  const blank = Object.fromEntries(fields.map(key => [key, ""]));
  if (!replace({ ...blank, cues: [{ text: "" }] })) return;
  switchSpace("lessonSpace");
  $("title").focus();
};

function publicLesson(data) {
  const valid = value => typeof value === "string" && value.trim() && value.length <= 300;
  if (!fields.every(key => valid(data?.[key])) ||
      !Array.isArray(data.cues) || !data.cues.length || data.cues.length > 12 ||
      !data.cues.every(cue => valid(cue?.text)) ||
      data.answer.trim().toLowerCase() === data.alternative.trim().toLowerCase())
    throw Error("Complete the lesson title, goal, scenes, question, two different answers and explanation in Lesson editor first.");
  return {
    ...Object.fromEntries(fields.map(key => [key, data[key].trim()])),
    cues: data.cues.map(cue => ({ text: cue.text.trim() })),
  };
}

function readingLesson(lesson, number) {
  const block = node("article", "");
  block.append(node("h3", number + ". " + lesson.title), node("strong", lesson.goal));
  for (const cue of lesson.cues) block.append(node("p", cue.text));
  const answer = node("details", "");
  answer.append(node("summary", "Check your answer"), node("strong", lesson.answer), node("p", lesson.feedback));
  const choices = node("ol", "");
  for (const choice of [lesson.answer, lesson.alternative].sort()) choices.append(node("li", choice));
  block.append(node("h4", lesson.question), choices, answer);
  return block;
}

function editBook(index, message) {
  selectedLesson = Math.max(0, Math.min(index, book.length - 1));
  bookDirty = true;
  error();
  renderBook(message);
}

const chapterLimit = 100;
function courseLesson(data) {
  const lesson = publicLesson(data);
  if (data.chapter !== undefined) {
    if (typeof data.chapter !== "string" || data.chapter.length > chapterLimit)
      throw Error("Each chapter title must be text of up to 100 characters.");
    if (data.chapter.trim()) lesson.chapter = data.chapter.trim();
  }
  return lesson;
}

function renderChapterPreview() {
  const headings = book.slice(0, selectedLesson + 1).filter(item => item.chapter);
  const heading = headings.at(-1);
  const box = $("bookPreview");
  box.replaceChildren();
  if (heading) box.append(node("h2", "Chapter " + headings.length + " · " + heading.chapter));
  box.append(book.length ? readingLesson(book[selectedLesson], selectedLesson + 1)
    : node("p", "Add a lesson to see what your students will read."));
}

function selectPreview(i) {
  if (!book[i]) return;
  const cards = $("bookList").children;
  cards[selectedLesson].classList.remove("active");
  selectedLesson = i;
  cards[i].classList.add("active");
  $("lessonJump").selectedIndex = i;
  $("previousLesson").disabled = i === 0;
  $("nextLesson").disabled = i === book.length - 1;
  $("lessonPosition").textContent = (i + 1) + " of " + book.length;
  renderChapterPreview();
  $("bookPreview").scrollTop = 0;
}
$("lessonJump").onchange = () => selectPreview($("lessonJump").selectedIndex);
$("previousLesson").onclick = () => selectPreview(selectedLesson - 1);
$("nextLesson").onclick = () => selectPreview(selectedLesson + 1);
$("findLesson").onclick = () => {
  const card = $("bookList").children[selectedLesson];
  card.querySelector("input").focus({ preventScroll: true });
  card.scrollIntoView({ block: "center" });
};

function copyLesson(lesson) {
  // Leave the title blank so adding the draft cannot silently replace its source.
  if (!replace({ ...lesson, title: "" })) return;
  switchSpace("lessonSpace");
  $("lessonTarget").textContent = "Copied from “" + lesson.title +
    "”. Give this draft a new title, then choose Add to course.";
  $("title").focus();
}

function renderBook(message = "") {
  $("bookActionHint").textContent = editingLesson
    ? "Update “" + editingLesson.title + "” with the current draft, including any title change."
    : "Current draft · " + ($("title").value.trim() || "Untitled lesson");
  const list = $("bookList");
  list.replaceChildren();
  $("lessonBrowser").hidden = book.length < 2;
  $("findLesson").hidden = !book.length;
  $("lessonJump").replaceChildren();
  $("chapterHelp").hidden = !book.length;
  $("bookCount").textContent = book.length === 1 ? "1 lesson" : book.length + " lessons";
  if (!book.length) list.append(node("p", "Try the sample in Lesson editor, or import one or more files created with Save draft."));
  book.forEach((lesson, i) => {
    const card = node("div", "");
    $("lessonJump").append(node("option", (i + 1) + ". " + lesson.title));
    const actions = node("div", "");
    actions.className = "row";
    function move(to) {
      book.splice(to, 0, ...book.splice(i, 1));
      editBook(to, "Lesson moved to position " + (to + 1));
    }
    const up = button("Move up", () => move(i - 1));
    const down = button("Move down", () => move(i + 1));
    up.disabled = i === 0;
    down.disabled = i === book.length - 1;
    actions.append(button("Preview", () => {
      selectPreview(i);
      $("bookPreview").focus({ preventScroll: true });
      $("bookHeading").scrollIntoView({ block: "start" });
    }), button("Edit lesson", () => {
      if (!replace(lesson)) return;
      linkLesson(lesson);
      switchSpace("lessonSpace");
      $("title").focus();
    }), button("Copy as draft", () => copyLesson(lesson)), up, down, button("Remove", () => {
      const extra = lesson.chapter ? " This also removes the chapter heading “" + lesson.chapter + "”." : "";
      if (!confirm("Remove “" + lesson.title + "” from this course?" + extra)) return;
      if (editingLesson === lesson) linkLesson(null);
      book.splice(i, 1);
      editBook(i, "Lesson removed.");
    }));
    const label = node("label", "Start a chapter here (optional)");
    const input = node("input", "");
    input.maxLength = chapterLimit;
    input.value = lesson.chapter || "";
    input.placeholder = "Chapter title";
    input.setAttribute("aria-label", "Chapter title at lesson " + (i + 1));
    input.oninput = () => {
      const title = input.value.trim();
      if (title) lesson.chapter = title;
      else delete lesson.chapter;
      bookDirty = true;
      $("bookMessage").textContent = "";
      refreshTitle();
      renderChapterPreview();
    };
    label.append(input);
    card.append(label, node("strong", (i + 1) + ". " + lesson.title), actions);
    list.append(card);
  });
  if (book.length) selectPreview(selectedLesson);
  else renderChapterPreview();
  $("bookMessage").textContent = message;
  refreshTitle();
}

function refreshTitle() {
  const title = $("bookTitle").value.trim();
  $("bookState").textContent = bookDirty ? "Unsaved course changes" : "Continue later";
  $("bookHeading").textContent = title || "Student preview";
  $("guideHint").textContent = !title
    ? "Enter a course title to continue."
    : !book.length
      ? "Add or import a lesson to unlock preview and download."
      : editingLesson
        ? "The guide uses the previous version of “" + editingLesson.title +
          "”. Choose Update lesson in course to include your edits."
        : "Review the lesson order and check each answer before sharing.";
  $("guideReview").disabled = $("bookExport").disabled = !title || !book.length;
  $("bookSave").disabled = !title || !book.length;
}
$("bookTitle").oninput = () => {
  bookDirty = true;
  refreshTitle();
  $("bookMessage").textContent = "";
};
$("bookBack").onclick = () => switchSpace("lessonSpace");
$("sendLesson").onclick = $("bookAdd").onclick = () => {
  switchSpace("lessonSpace");
  if (!validate(3)) return;
  try {
    const lesson = publicLesson(draft());
    const target = book.indexOf(editingLesson);
    const matches = book.filter(item => item.title === lesson.title && item !== editingLesson);
    if (matches.length && (matches.length > 1 || target >= 0)) {
      show(0);
      error("Another lesson already has this title. Choose a different title.");
      $("title").focus();
      return;
    }
    let position = target;
    if (matches.length) {
      if (!confirm("Replace “" + lesson.title + "” in your course? Cancel to keep both and change the draft title.")) return;
      position = book.indexOf(matches[0]);
    }
    const adding = position < 0;
    if (adding) position = book.length;
    if (book[position]?.chapter) lesson.chapter = book[position].chapter;
    book[position] = lesson;
    linkLesson(null);
    switchSpace("courseSpace");
    editBook(position, (adding ? "Lesson added. " : "Lesson updated. ") +
      ($("bookTitle").value.trim() ? "Save course to keep your changes." : "Name your course and save a copy."));
    if (!$("bookTitle").value.trim()) $("bookTitle").focus();
    else $("bookMessage").scrollIntoView({ block: "nearest" });
  } catch (e) { error(e.message); }
};

async function readCourseFile(file) {
  if (file.size > 5000000) throw Error("Choose a Studio file under 5 MB.");
  try { return JSON.parse(await file.text()); }
  catch { throw Error("Choose a JSON file saved by Studio."); }
}
$("bookImport").onclick = () => $("bookFiles").click();
$("bookOpen").onclick = () => $("bookFile").click();
for (const id of ["bookFiles", "bookFile"]) {
  $(id).onchange = async () => {
    const files = [...$(id).files];
    $(id).value = "";
    if (!files.length) return;
    $("courses").inert = true;
    try {
      if (id === "bookFiles") {
        const added = [];
        for (const file of files) added.push(publicLesson((await readCourseFile(file))?.draft));
        const first = book.length;
        book.push(...added);
        editBook(first, "Imported " + added.length + ". Review each question before sharing.");
      } else {
        const data = await readCourseFile(files[0]);
        if (data?.format !== "studio-guide-1" || typeof data.title !== "string" ||
            !data.title.trim() || data.title.length > 160 || !Array.isArray(data.lessons) || !data.lessons.length)
          throw Error("Choose a file created with Save course. Use Import lesson drafts for individual lessons.");
        const lessons = data.lessons.map(courseLesson);
        if (bookDirty && !confirm("Replace your unsaved course?")) return;
        linkLesson(null);
        book = lessons;
        $("bookTitle").value = data.title;
        selectedLesson = 0;
        bookDirty = false;
        error();
        renderBook("Course opened.");
      }
    } catch (e) { error(e.message); }
    finally { $("courses").inert = false; }
  };
}

function downloadBook(name, blob) {
  const link = node("a", "");
  link.href = URL.createObjectURL(blob);
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 30000);
}
$("bookSave").onclick = () => {
  const data = { format: "studio-guide-1", title: $("bookTitle").value.trim(), lessons: book };
  const blob = new Blob([JSON.stringify(data)], { type: "application/json" });
  if (blob.size > 5000000) return error("Split this course into smaller guides to save it under 5 MB.");
  downloadBook("course.json", blob);
  bookDirty = false;
  refreshTitle();
  $("bookMessage").textContent = "Open course restores this JSON copy. Share the HTML file with students.";
};
function studentGuide() {
  const title = $("bookTitle").value.trim();
  const doc = document.implementation.createHTMLDocument(title);
  doc.documentElement.lang = "en";
  const charset = node("meta", "");
  charset.setAttribute("charset", "utf-8");
  const viewport = node("meta", "");
  viewport.name = "viewport";
  viewport.content = "width=device-width, initial-scale=1";
  doc.head.prepend(charset, viewport);
  doc.head.append(node("style", "body{max-width:42rem;margin:auto;padding:1rem;font:18px/1.65 system-ui;color:#192742;overflow-wrap:anywhere}article{border-top:1px solid #ccd3de;margin:2rem 0}h3{font-size:1.45rem}summary,a{cursor:pointer;color:#493db0}details{background:#f4f6fa;padding:1rem;border-radius:12px}p{white-space:pre-wrap}"));
  const contents = node("div", "");
  contents.id = "contents";
  doc.body.append(node("h1", title), contents);
  let chapter = 0, list;
  book.forEach((lesson, i) => {
    if (lesson.chapter || !list) {
      if (lesson.chapter) {
        const heading = "Chapter " + (++chapter) + " · " + lesson.chapter;
        contents.append(node("h2", heading));
        doc.body.append(node("h2", heading));
      }
      list = node("ol", "");
      list.start = i + 1;
      contents.append(list);
    }
    const block = readingLesson(lesson, i + 1);
    block.id = "lesson-" + (i + 1);
    const entry = node("li", "");
    const link = node("a", lesson.title);
    link.setAttribute("href", "#" + block.id);
    entry.append(link);
    list.append(entry);
    const back = node("a", "Back to contents");
    back.setAttribute("href", "#contents");
    block.append(back);
    doc.body.append(block);
  });
  return doc;
}

$("guideReview").onclick = () => {
  const pages = $("guidePages");
  const doc = studentGuide();
  pages.replaceChildren(...doc.body.children);
  $("guideDialog").showModal();
  pages.scrollTop = 0;
};
$("closeGuide").onclick = () => $("guideDialog").close();
$("guideDialog").onclose = () => $("guidePages").replaceChildren();
// Keep contents navigation inside the preview without changing Studio's URL.
$("guidePages").onclick = (event) => {
  const link = event.target.closest("a");
  if (!link) return;
  event.preventDefault();
  const target = $("guidePages").querySelector(link.getAttribute("href"));
  target.tabIndex = -1;
  target.focus({ preventScroll: true });
  target.scrollIntoView({ block: "start" });
};
$("guideDownload").onclick = $("bookExport").onclick = () => {
  const doc = studentGuide();
  downloadBook("student-guide.html", new Blob(["<!doctype html>", doc.documentElement.outerHTML], { type: "text/html" }));
};
