## Task: fix the layout of chapter $chapter_id

The draft video of $chapter_id was rendered and measured. These problems remain:

$problems

Frames at the end of every narration cue, in order:

$frames

View the frames these problems concern, then fix `animations/$part_id.py`. Move or shorten labels, or place
them with `next_to` on a free side. Do not hide a problem by deleting what the narration explains, and keep
the narration, cue order and data unchanged. When text must cross a line on purpose, leave it and say why.

Update `docs/reviews/${chapter_id}_frames.md`: one section per frame, titled with its file name, that
describes what you see in the image. The factory renders and measures the scene again after this step.
