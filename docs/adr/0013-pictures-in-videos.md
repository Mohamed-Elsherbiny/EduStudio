# ADR 0013: Pictures of the things a video names

Status: accepted (awaiting review) · 2026-12-31

## Context

Lesson videos showed only text. In animated courses Copilot had helpers for plots and equations, so it drew a
ship or the Earth as a circle.

## Decision

1. **One library for both kinds of video.** `course_kit.pictures` has 268 pictures with English and French words.
   `NarratedScene.picture(name)` draws one. Nothing is downloaded or generated when a video is made.
2. **Drawings come before artwork.** Common objects are built from Manim shapes in `course_kit.video.drawings`. Their
   named `parts` can move, so wheels roll and a pendulum swings. Ready-made artwork covers the other names. Copilot
   draws a chapter's main objects itself and uses artwork only for background things.
3. **Lesson videos match words.** The lesson template draws up to three named objects when their words are spoken.
   This also works for lessons written by hand or with a small local model. Ideas such as speed have a picture that is
   used only when a scene names no object. Phrases such as "decision tree" are listed in `ignore`.
4. **Copilot is told to use it.** The prompts and the scene skill forbid a dot, circle or box in place of a real
   object. The chapter prompt also covers courses made before this change, whose copied skill asks for basic shapes.
5. **Courses can add drawings** as `assets/pictures/<name>.svg`. A changed file makes the videos that use it stale.
6. **Artwork.** Microsoft Fluent Emoji (MIT), plus original drawings of technical objects. Only plain filled paths,
   because Manim ignores gradients and masks. `scripts/build_pictures.py` rebuilds the Fluent files.

## Consequences

- Word matching does not understand context, so a word with two meanings can show the wrong picture. Edit the
  sentence, or add the phrase to `ignore`.
- Existing videos do not change until they are made again.
