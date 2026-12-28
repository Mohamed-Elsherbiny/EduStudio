# My courses

Start **Course Studio.command** on macOS or **Course Studio.cmd** on Windows from the extracted [source ZIP](https://github.com/Mohamed-Elsherbiny/EduStudio/archive/refs/heads/main.zip). Install [uv](https://docs.astral.sh/uv/getting-started/installation/) first. On Linux, run this from the extracted folder.

```bash
uv run --locked --no-dev --extra factory --extra classroom edustudio studio --edit
```

Leave the terminal open. First launch downloads Python dependencies. The course library runs on your computer. It needs no hosting account, Node installation or API key. Creating a course from your files also needs either the [GitHub Copilot CLI](https://docs.github.com/copilot/how-tos/copilot-cli) signed in with `copilot login`, or an open-source model on your computer. The released 2.0.1 package predates this workflow.

## Create a course from your material

1. Choose **Create from my material**. Drop in PowerPoint, Word, PDF, Jupyter notebooks, Excel, CSV, code, LaTeX, Markdown, images or a ZIP of a folder. Use up to 60 files of 200 MB each and 1 GB in total. Studio copies and reads them on your computer.
2. Check the list. Remove anything private, such as student names or grades. Fix or replace a file marked **Could not be read**.
3. Choose a length and language. Say who the course is for and what to emphasise or leave out.
4. Under **Prepared by**, choose who reads the files and writes the course. See [Choose a model](#choose-a-model). Then suggest a plan. You can leave the page while it works, but keep Studio running.
5. Review the sections and lessons. Each lesson names the files it came from. Rename, reorder, add or remove lessons and check the listed assumptions. **Change files or suggest again** asks for another version based on your edits.
6. Choose **Write the lessons**. Each one gets an explanation, a worked example and a practice question. Finished lessons are kept if you stop or a request fails. Use **Write again** for a single lesson.
7. Open **Read the written lesson** and check every fact and answer. Studio recalculates simple sums, asks for one correction and marks what still looks wrong. It cannot confirm that a lesson is right.
8. Choose **Create course** and finish it in the editor. Calculation warnings stay on a lesson until it is corrected. Equations, code and figures from your files are described in words and not carried over yet.

Unfinished plans stay on the home screen. Studio keeps its private copy of the files with the course and deletes it when you delete the plan or the course.

### Choose a model

| Prepared by | What happens to your files |
| --- | --- |
| **GitHub Copilot** | The text and pictures are sent to GitHub Copilot and use your allowance. Needs the Copilot CLI signed in. |
| **Ollama** | An open-source model runs on this computer. Install [Ollama](https://ollama.com), download a model such as `ollama pull qwen3:8b` and choose it from the list. |
| **Another local server** | Uses a server on this computer with a chat completions address, such as LM Studio or llama.cpp. |

Local models read text only. Long files are shortened to excerpts from every section, and Studio shows how much was read. Small models make more mistakes, especially in calculations. Studio never switches from a local model to an online one.

## Make narrated videos

1. Open a finished lesson and find **Narrated videos** beside the editor.
2. Choose a voice and quality. The voices are US English, so they do not suit a course in another language.
3. The first time, allow the download of the video tools and voice. It can take several GB.
4. Choose **Make video for this lesson** or make all missing videos. You can keep editing, but keep Studio running.
5. Watch the video in the panel or the student preview. Download the MP4, the captions or a lesson website as a ZIP.

Each scene becomes a narrated, captioned Manim slide that shows its text. Drawings and custom animations still need the course factory. Editing a lesson hides its video until you make it again. The offline HTML guide does not include videos.

## Build a guide

1. Choose **Try a sample** to explore the robot course or **New blank course** to start with an empty lesson. Each creates a new local project.
2. Name the course. Give the first lesson a title and a goal students can demonstrate. Use the chapter field only on the first lesson of each chapter.
3. Write scenes or open **Start from notes or a PDF**. Readable PDFs are limited to 25 MB, the first 20 pages and 24,000 characters. Select the useful text by editing it down to 1–12 nonempty lines of up to 300 characters each. Apply the lines before changing lessons. Unapplied source notes are temporary.
4. Write one question, two different answers and an explanation. Select **Student preview** and try both answers. A wrong answer asks students to try again without showing the explanation. On a wide window the preview updates beside the editor. On a small one choose **Edit lesson** to return.
5. Choose **Add lesson** to continue. Drag a lesson or use the arrow buttons to reorder it. A chapter heading travels with its lesson. Undo and redo cover the last 50 edits while the course is open and return you to the lesson you changed. Typing without a pause counts as one edit.
6. Edits save automatically after a short pause. Wait for **Saved locally** before closing the tab, or press Ctrl+S (⌘S on macOS) to save at once. Refreshing the page returns to the same lesson. If **Share** lists unfinished lessons, select one to jump to its first missing field.
7. Return to **My courses** to find the project by title, duplicate it or delete it. Deleting is permanent, so choose **Download JSON** first if you may need it again. If a second tab saved first, use **Save a copy** to keep both versions.

## Draft with a local model

If you already have Ollama running with a downloaded model, enter your notes and choose **Find local models**. Select the model and press **Draft from notes**. Compare the proposed scenes, question and answers with your material. **Apply reviewed draft** replaces the current lesson after confirmation. The lesson then saves automatically. Undo restores the previous version while the course is open. You can always type the lesson manually.

## Choose what to share

| Goal | Action |
| --- | --- |
| Give students an offline guide | Complete every lesson. Choose **Review & export HTML**, then **Preview full guide** and **Download student guide (.html)**. The file includes answers, so use it for practice. |
| Narrate one lesson | Use [Narrated videos](#make-narrated-videos) beside the editor. **Open in Lesson studio** opens a copy where you can preview the voice first. |
| Keep an editable backup | Choose **Download JSON**. On the home screen use **Import JSON** to create a new project from a guide or a lesson draft. Private draft notes are omitted. |
| Build a hosted course with accounts | Choose **Download course material** to export a Markdown outline with goals, scenes and practice choices. In **Cloud publishing** choose **Open advanced tools** and add the Markdown file as source material for a new build. Review the generated content and grading policy before publishing. Follow [Full Course Studio](full-course-studio.md) for a separate factory project. |

Export copies open in the existing browser editor. Changes there do not sync back. Return to **My courses** to edit the original. The HTML guide contains text and self-checks. It does not record grades or include narrated media.

## Storage and recovery

The local library lives in `~/Course Kit/Studio/library.sqlite3` under your user account. Files added for a course plan are copied to `~/Course Kit/Studio/material`. Videos are in `~/Course Kit/Studio/video` and are deleted with their course. Keep backups on a private device. Check for **Saved locally** before quitting. **Not saved** means the last edits exist only in the open tab. A project can contain up to 100 lessons and 3 MB of course data. Keep original PDFs and lesson drafts separately. Existing course folders stay in place.

If you see only the lesson editor, run the command above from the current source checkout with the factory extra. If the port is busy add `--port 8602`. Without `--edit`, Studio only shows summaries of supplied course folders.

## Registered course jobs (development API)

When launching the editing Studio with an existing factory course, pass `--course /path/to/course` (repeatable), or run from the course directory. The FastAPI adapter exposes local job list/status, prepared validation or draft full-build review, explicit approval, cancellation and reviewed resume. It accepts only course IDs derived from those registered folders; the browser may not supply arbitrary paths, command strings or execution plans. The same worker and job records power the advanced tools. Review a new plan if content or build inputs change; the build review identifies the saved Copilot model and fingerprints the outline, converted source files and factory configuration. No model traffic occurs during preview. Custom agents, detailed logs and other plans remain in the advanced tools. Approval is session-local; status survives Studio restart. The UI for these endpoints is not yet integrated into My courses.

## For contributors

The React and TypeScript sources live in [ui](../ui). From that directory run `npm ci` and `npm run build` to type-check and rebuild the bundled JS and CSS. Commit those assets with the source. The FastAPI adapter reuses the existing Python workspace for local models, narration, generation and advanced tools. It serves only loopback requests and checks origin and session token for writes.

Run `uv run --with playwright python -m playwright install chromium` then `uv run --with playwright python -m pytest tests/test_dashboard.py tests/test_planner.py tests/test_videos.py tests/test_creator_browser.py`. Use a disposable workspace. The wheel CI also installs the factory extra and runs the React dashboard tests with an explicit Chrome executable, rather than silently skipping the browser cases. Test real provider sign-in and deployment separately.
