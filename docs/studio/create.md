---
title: Use your own materials
heading: Use your own materials
label: 02 / YOUR MATERIALS
summary: Choose the simplest path for one lesson or a whole course.
---

## One lesson from notes or a PDF

1. In **My courses**, choose **New blank course**. Give the course a name, then give the first lesson a title and one learning goal.
2. Open **Start from notes or a PDF**. Paste a short passage into **Source notes**, or upload a searchable PDF up to 25 MB. Studio reads the first 20 pages and at most 24,000 characters. For a scanned page, paste text you already have instead.
3. Keep only the material needed for the goal. For a manual draft, use one idea per line: 1–12 lines, up to 300 characters each. Select **Use … lines as scenes**. To draft with a local model instead, follow [Draft with Ollama](quick.md#draft-with-ollama-optional). Apply or copy notes before leaving the lesson; unapplied notes are temporary.
4. Add a question that checks the learning goal. Make the wrong choice a plausible mistake and use the explanation to show why the right answer works. In **Student preview**, try both choices. Wait for **Saved locally** before you leave.

Use **Add lesson** to continue in the same course. If this is your first time, [try the sample PDF first](quick.md).

## A course from several files

1. In **My courses**, choose **Create from my material**. Add the slides, notebooks, documents or other files you want to teach from. Remove private material and check that Studio can read each file.
2. Describe your audience and what they should learn. Under **Prepared by**, choose who reads your material: **GitHub Copilot**, **Ollama**, or **Another local server** such as LM Studio. With a local server, use its local chat address and exact model name. Studio does not fall back from a local model to Copilot.
3. Suggest a plan, then review the proposed sections, lessons and assumptions before choosing how to build it.

- **Quick lessons** gives you editable lesson text and optional narrated slides. Use it if you want to stay local and avoid Copilot.
- **Animated course** makes custom Manim animations and requires Copilot. Choose it only if you want that workflow.

See the [My courses reference](https://github.com/Mohamed-Elsherbiny/EduStudio/blob/main/docs/course-library.md) for supported file types, course settings and model choices.
