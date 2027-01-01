# My courses

Start **Course Studio.command** on macOS or **Course Studio.cmd** on Windows from the extracted [source ZIP](https://github.com/Mohamed-Elsherbiny/EduStudio/archive/refs/heads/main.zip). Install [uv](https://docs.astral.sh/uv/getting-started/installation/) first. On Linux, run this from the extracted folder.

```bash
uv run --locked --no-dev --extra factory --extra classroom edustudio studio --edit
```

Leave the terminal open. First launch downloads Python dependencies. The course library runs on your computer. It needs no hosting account, Node installation or API key. Creating a course from your files also needs either the [GitHub Copilot CLI](https://docs.github.com/copilot/how-tos/copilot-cli) signed in with `copilot login`, or an open-source model on your computer. The released 2.0.1 package predates this workflow.

## Create a course from your material

1. Choose **Create from my material**. Drop in PowerPoint, Word, PDF, Jupyter notebooks, Excel, CSV, code, LaTeX, Markdown, images or a ZIP of a folder. Use up to 60 files of 200 MB each and 1 GB in total. Studio copies and reads them on your computer.
2. Check the list. Remove anything private, such as student names or grades. Fix or replace a file marked **Could not be read**.
3. Choose a length, language and whether to include **Interactive coding exercises** (`Auto`, `Include in every lesson`, or `No coding exercises`). Say who the course is for and what to emphasise or leave out.
4. Under **Prepared by**, choose who reads the files and writes the course. See [Choose a model](#choose-a-model). Then suggest a plan. You can leave the page while it works, but keep Studio running.
5. Review the sections and lessons. Each lesson names the files it came from. Rename, reorder, add or remove lessons and check the listed assumptions. **Change files or suggest again** asks for another version based on your edits.

Then choose what to make.

| | Animated course | Quick lessons |
| --- | --- | --- |
| Videos | Manim animations made for each topic, with narration | Narrated lesson text with pictures of the things it names |
| Practice | Interactive activities, questions and coding exercises | A question and coding exercises |
| Changes | Describe them to Copilot | Edit the text yourself |
| Written by | GitHub Copilot | GitHub Copilot or a model on your computer |
| Time | Often hours for a whole course | Minutes |

### Animated course

You need the GitHub Copilot CLI, Git and LaTeX with `dvisvgm` (MacTeX, TeX Live or MiKTeX). Studio tells you if one is missing.

1. Select **Animated course**, a teaching approach and, if you like, a Copilot model. Choose **Continue to the animated course**. This makes a course folder on your computer and sends nothing.
2. Read what the build does, then choose **Build the first chapter**. The first build also downloads the video and voice tools, which can take several GB. You can close the page or Studio while it works. Keep the computer on and awake.
3. Watch the video, choose **Prepare the student preview** and try the activity. Check every fact, equation and answer.
4. Write what should change and choose **Ask Copilot for these changes**. Repeat until you like the chapter.
5. Build one more chapter or all the remaining ones. Studio estimates the time and Copilot requests from the chapters already built.
6. When you have no more changes, choose **Make 1080p videos**. A change made later turns the videos it affects back into drafts.

If the work stops, choose **Continue where it stopped**. Finished steps are kept. **Details and course folder** shows the full output.

Copilot can edit files and run programs with your user account while it builds. It is told to stay in the course folder, but this is not a sandbox. Remove private data from your files first.

Animated courses are ordinary [complete courses](full-course-studio.md) in `~/Course Kit/Courses`. They also appear in **Tools**, and the `edustudio` commands work in their folders. To put one online, follow [Package and publish](full-course-studio.md#package-and-publish).

### Quick lessons

6. Select **Quick lessons** and choose **Write the lessons**. Each one gets an explanation, a worked example and a practice question. Finished lessons are kept if you stop or a request fails. Use **Write again** for a single lesson.
7. Open **Read the written lesson** and check every fact and answer. Studio recalculates simple sums, asks for one correction and marks what still looks wrong. It cannot confirm that a lesson is right.
8. Choose **Create course** and finish it in the editor. Calculation warnings stay on a lesson until it is corrected. Equations, code and figures from your files are described in words and not carried over yet.

Unfinished plans stay on the home screen. Studio keeps its private copy of the files with the course and deletes it when you delete the plan or the course.

### Choose a model

| Prepared by | What happens to your files |
| --- | --- |
| **GitHub Copilot** | The text and pictures are sent to GitHub Copilot and use your allowance. Needs the Copilot CLI signed in. |
| **Ollama** | A downloaded model runs on this computer. [Install Ollama and download a model](studio/quick.md#draft-with-ollama-optional), then choose it from the list. Studio lists downloaded models but does not install Ollama or pull models. |
| **Another local server** | Start a local chat completions server such as LM Studio or llama.cpp. Enter its **Server address** (for example `http://127.0.0.1:1234/v1` for LM Studio) and the exact **Model name** exposed by the server. |

Local models read text only. Long files are shortened to excerpts from every section, and Studio shows how much was read. Small models make more mistakes, especially in calculations. Studio never switches from a local model to an online one.

## Fill practice with AI

Every lesson has **Fill practice with AI** under **Practice**. It writes the question, both answers, the explanation and a Python coding exercise from the lesson's title, goal and scenes.

1. Write at least one scene. The practice is based on it.
2. Studio uses GitHub Copilot unless you open **change** and choose a model on this computer. Only the course title and the text of the chosen lessons are sent.
3. Under **Coding exercise**, keep **Auto**, ask for one in every lesson or turn them off.
4. Choose **Fill this lesson**, or **Fill all unfinished lessons** for the whole course. Text you already wrote is kept. When a lesson is complete, **Write new practice** replaces its question and coding exercises after you confirm.
5. Read each answer and the notes marked ⚠. Read the exercise code, then choose **Verify exercise**. Studio never runs AI-written code until you do. Verifying runs it on this computer with a time limit, not in a sandbox.

You can keep editing while it works. A lesson you change meanwhile is left alone. Undo removes the filled text.

## Make narrated videos

1. Open a finished lesson and find **Narrated videos** beside the editor.
2. Choose a voice (English voices and `Siwis (French)`) and quality.
3. The first time, allow the download of the video tools and voice. It can take several GB.
4. Choose **Make video for this lesson** or make all missing videos. You can keep editing, but keep Studio running.
5. Watch the video in the panel or the student preview. Download the MP4, the captions or a lesson website as a ZIP.

Each scene becomes a narrated, captioned Manim slide that shows its text. When a scene names things such as a car, an airplane or a person, up to three pictures are drawn as the words are spoken, so concrete examples make better videos. A scene that names nothing keeps the previous pictures. Videos made before this feature stay as they are until you choose **Make this video again**. For animations of the idea itself make an [animated course](#animated-course). Editing a lesson hides its video until you make it again. The offline HTML guide does not include videos.

## Interactive coding exercises and Streamlit app

1. Under **Interactive coding** in any lesson, add one or more Python coding exercises with instructions, starter code, a reference solution and automated `def test_...():` checks. Use **Verify exercise** to confirm that the solution passes every test and the starter fails as expected.
2. In the **Streamlit app** panel beside the editor, select **Preview Streamlit app** to launch the full multi-chapter Streamlit course locally (including your rendered videos, captions, voice-over, questions and browser-based Pyodide Python coding sessions), or **Export Streamlit app (.zip)** to download a self-contained Streamlit course package. The app uses the **Course language**. Exporting leaves a running preview open.

### Publish the Streamlit app

1. Extract the ZIP and put its files at the root of a private GitHub repository. They include the answers and exercise solutions.
2. In [Streamlit Community Cloud](https://share.streamlit.io/) choose **Create app**, the repository, `streamlit_app.py` and Python 3.12. The included `requirements.txt` installs the player.
3. Open the link in a signed-out window and check it before sharing.

Students practise anonymously and nothing is stored or graded. For sign-in, submissions or grades use a [complete course](full-course-studio.md).

## Build a guide

1. Choose **Try a sample** to explore the sample course or **New blank course** to start with an empty lesson. Each creates a new local project.
2. Name the course and set the **Course language**. It is used for the student guide, the Streamlit app and the suggested voice. Give the first lesson a title and a goal students can demonstrate. Use the chapter field only on the first lesson of each chapter.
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
| Give students an offline guide | Complete every lesson. Choose **Download student guide (.html)**. The file includes answers, so use it for practice. |
| Narrate one lesson | Use [Narrated videos](#make-narrated-videos) beside the editor. |
| Put an interactive course online | Choose **Export Streamlit app (.zip)** and follow [Publish the Streamlit app](#publish-the-streamlit-app). |
| Keep an editable backup | Choose **Download JSON**. On the home screen use **Import JSON** to create a new project from a guide or a lesson draft. Private draft notes are omitted. |
| Build a hosted course with accounts | Choose **Download course material** to export a Markdown outline with goals, scenes and practice choices. Use the file as source material for a new [complete course](full-course-studio.md). Review the generated content and grading policy before publishing. |

The HTML guide contains text and self-checks. It does not record grades or include narrated media.

## Storage and recovery

The local library lives in `~/Course Kit/Studio/library.sqlite3` under your user account. Start with `--library DIR` or set `COURSE_KIT_STUDIO_LIBRARY` to use another folder. Files added for a course plan are copied to `~/Course Kit/Studio/material`. An animated course keeps its own copy in its folder in `~/Course Kit/Courses`. Videos are in `~/Course Kit/Studio/video` and are deleted with their course. Keep backups on a private device. Check for **Saved locally** before quitting. **Not saved** means the last edits exist only in the open tab. A project can contain up to 100 lessons and 3 MB of course data. Keep original PDFs and lesson drafts separately. Existing course folders stay in place.

If you see **EduStudio (read-only)**, restart with `--edit`. Without it Studio only shows the outlines of supplied course folders. If port 8601 is taken, Studio prints the address it uses instead.

## Registered course jobs (development API)

When launching the editing Studio with an existing factory course, pass `--course /path/to/course` (repeatable), or run from the course directory. The FastAPI adapter exposes local job list/status, prepared validation or draft full-build review, explicit approval, cancellation and reviewed resume. It accepts only course IDs derived from those registered folders; the browser may not supply arbitrary paths, command strings or execution plans. The same worker and job records power the `edustudio jobs` commands. Review a new plan if content or build inputs change; the build review identifies the saved Copilot model and fingerprints the outline, converted source files and factory configuration. No model traffic occurs during preview. Custom agents, detailed logs and other plans remain in the `edustudio jobs` commands. Approval is session-local; status survives Studio restart. The UI for these endpoints is not yet integrated into My courses.

## For contributors

The React and TypeScript sources live in [ui](../ui). From that directory run `npm ci` and `npm run build` to type-check and rebuild the bundled JS and CSS. Commit those assets with the source. The FastAPI server reuses the Python engine for local models, narration and generation. It serves only loopback requests and checks origin and session token for writes.

Run `uv run --with playwright python -m playwright install chromium` then `uv run --with playwright python -m pytest tests/test_dashboard.py tests/test_planner.py tests/test_practice.py tests/test_videos.py`. Use a disposable workspace. The wheel CI also installs the factory extra and runs the React dashboard tests with an explicit Chrome executable, rather than silently skipping the browser cases. Test real provider sign-in and deployment separately.
