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
function error(msg = "") {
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
    "Create course",
  ][page];
  preview();
  window.scrollTo(0, 0);
}
function validate(target) {
  const d = draft();
  const problems = [
    !d.title || !d.goal ? "Enter a lesson title and a learning goal." : "",
    lines.some((s) => !s.trim() || s.length > 300)
      ? "Write 1–300 characters in each scene or remove empty scenes."
      : "",
    fields.some((k) => !d[k])
      ? "Complete the question, both choices and the explanation."
      : d.answer.toLowerCase() === d.alternative.toLowerCase()
        ? "Write two different answer choices."
        : !$("verify").hidden && !$("checked").checked
          ? "Confirm that the choices have different meanings."
          : "",
  ];
  for (let i = 0; i < target; i++)
    if (problems[i]) {
      show(i);
      error(problems[i]);
      return false;
    }
  return true;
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
  fields.forEach((k) => ($(k).value = d[k]));
  $("notes").value = notes;
  lines = d.cues.map((c) => c.text);
  index = 0;
  scenes();
  change();
  show(0);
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
  if (dirty || exerciseDirty) {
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
  if (id !== "courseSpace" || $("courseFrame").hasAttribute("src")) return;
  $("spaces").inert = true;
  $("retryTools").hidden = true;
  await run("Opening course tools…", async () => {
    const { url } = await request("tools");
    $("courseFrame").src = url;
    $("courseFrame").hidden = false;
  });
  $("retryTools").hidden = !$("courseFrame").hidden;
  $("spaces").inert = false;
}
for (const id of Object.keys(workspaces)) $(id).onclick = () => switchSpace(id);
$("retryTools").onclick = () => switchSpace("courseSpace");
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
