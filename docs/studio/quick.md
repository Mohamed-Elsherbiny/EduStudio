---
title: Make your first lesson
heading: Make your first lesson
label: 01 / FIRST LESSON
film: quick
sample_video: quick
summary: Use a short PDF to make a three-scene lesson with a practice question. No Copilot or video tools required.
alt: The My courses editor imports a PDF, drafts with Ollama, checks both answers in Student preview, and shows the Narrated videos controls.
---

## Try the robot lesson

[Download the sample PDF](sample/robot.pdf) and [play the finished video](#finished). The GIF uses the current **My courses** editor. It shows a real Ollama draft with `qwen2.5:3b`, then checks both answers in **Student preview**. It skips waiting for Ollama and ends at the video setup controls.

## Open Studio

1. Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and extract the [current source ZIP](https://github.com/Mohamed-Elsherbiny/EduStudio/archive/refs/heads/main.zip).
2. Open **Course Studio.command** on macOS or **Course Studio.cmd** on Windows. On Linux, run this from the extracted folder:

        uv run --locked --no-dev --extra factory --extra classroom edustudio studio --edit

3. Keep the terminal open. In **My courses**, choose **New blank course** and give the course a name.
4. Open **Start from notes or a PDF** in the lesson editor. Upload the sample or paste a short passage into **Source notes**. Studio reads searchable PDFs up to 25 MB, using at most the first 20 pages and 24,000 characters. For a scanned page, paste the text instead.

## Draft the lesson

### Write it yourself (no extra setup)

Set **Lesson title** to **Robot position estimation**. Replace the extracted **Source notes** with these three lines to turn the PDF into short teaching scenes:

1. A robot predicts its position is 10 m. Its GPS measures 14 m.
2. The GPS measurement is 4 m higher than the prediction.
3. Use a Kalman gain of 0.25: move the estimate one quarter of the way toward the GPS reading.

Enter one line per scene, without the numbers. Click **Use 3 lines as scenes**, then go to [Check what students will learn](#check-what-students-will-learn).

### Draft with Ollama (optional)

Studio finds models that are already downloaded. It does not install Ollama or download a model for you, and you do not need a Copilot account.

1. On a Mac, [download Ollama](https://ollama.com/download/mac), move the app to **Applications**, open it and finish its first-run setup. On another system, use the [Ollama installer for your platform](https://ollama.com/download).
2. In Terminal, download a starter model (about 2 GB on disk):

        ollama pull qwen2.5:3b

3. Leave Ollama running. With text in **Source notes**, click **Find local models**, choose `qwen2.5:3b` under **Downloaded model**, then click **Draft from notes**. If no model appears, check that Ollama is open and the download completed, then click **Find local models** again.
4. Read the proposed scenes, question and answers. Choose **Apply reviewed draft** only if you want to replace the current lesson. You can edit the result before sharing it.

## Check what students will learn

Fill in **Learning goal** and **Practice**, or compare the Ollama draft with these values and correct it:

- **Learning goal:** Update a position estimate using a Kalman gain.
- **Question:** What is the updated position?
- **Correct answer:** 11 m
- **Other choice:** 14 m
- **Explanation:** The robot moves one quarter of the way from 10 m to 14 m: `10 + 0.25 × (14 − 10) = 11 m`.

Open **Student preview** and try **14 m** first. It should invite you to try again without revealing the answer. Choose **11 m** and check that the explanation appears. Wait for **Saved locally** before closing the editor.

## What next?

- [Make and check a narrated video](render.md) with captions.
- [Share the text guide](publish.md#share-without-video) if you do not need a video.
- [Use your own materials](create.md) for your next lesson.

<span id="finished"></span>
