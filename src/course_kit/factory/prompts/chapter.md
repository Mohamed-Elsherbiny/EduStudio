## Task: build chapter $chapter_id "$chapter_title" of $part_id

Follow the skill `add-course-part` restricted to this one chapter, with the skills
`author-narration`, `author-manim-scene` and `build-activity`. Specification:
`docs/${part_id}_specification.md`. Outline entry:

```json
$chapter_json
```

Sources for this chapter: $sources. Read them before writing.

Build, in this order:

1. Numerical core in `src/$package/core/` (no Streamlit/Manim imports) and the per-part glue in
   `src/$package/course/$part_id.py`, with unit tests (`tests/test_${part_id}_core.py`).
2. Lesson content in `content/$part_id/lesson.json`: the chapter with the fields its pedagogical
   strategy needs (see below), its activity (`try_this`, `teacher_notes`) and narration
   `content/$part_id/narration/$chapter_id.json`
   (about 6 to 10 cues of 25 to 45 words, one animation beat each; plain speakable prose). Set the
   chapter's optional `sources` to the files under `sources/` that it actually uses (paths as in the
   outline, for example `sources/md/notes.md.md`).
3. The scene class in `animations/$part_id.py` (a `NarratedScene` with `part_id`/`chapter_id`,
   one `with self.cue(...)` block per cue, content above `CAPTION_SAFE_Y`).
   Draw the real things. Whenever the narration names an object, vehicle, place, device, animal or
   person, draw it and animate what the narration says: the ship sails along its path and rolls with
   its axes, the wheels turn, the satellite sends a line to the receiver. Never use a dot, circle or
   plain box as a stand-in for a real object. Choose in this order:
   a. `self.picture("car", height=1.8, label="...")` when `uv run course-kit pictures` marks it as a
      `Manim drawing`. Its movable pieces are in `car[0].parts["wheels"]`; `travel(car, RIGHT * 3)`
      from `course_kit.video.drawings` drives it with rolling wheels.
   b. Your own drawing from Manim shapes, as a function in `animations/common.py` that returns a
      `VGroup` with named pieces. Do this for the chapter's main objects, and whenever a part moves
      or the geometry matters. Use several shapes, so that a learner recognises it without the label.
   c. The ready-made pictures in the same list, only for secondary or background things.
   Lay out each beat so that nothing collides: labels beside their objects with `next_to`, no arrow through a
   label, no object over the origin or axes it explains, and no heading left from an earlier beat. The factory
   measures this. Choose the view that shows the axes: `self.picture("ship", view="above")` for heading, surge and
   sway (starboard points down the screen), `view="behind"` for roll (`Rotate(ship, -angle)` rolls to starboard),
   the side view for pitch. Group an object with its axes and rotate the group about its origin. Show the motion
   the narration describes in every beat that describes one, with more than a fade.
   Bring drawings in with `Create` or `DrawBorderThenFill`. Keep equations, axes and plots where they
   carry the idea, attached to the object they describe. This replaces any older rule that allows
   basic shapes only.
4. The activity in `src/$package/ui/` registered in `render_lab`, with an AppTest test.
5. The chapter's coding `exercises` as the guide below says, checked with
   `uv run course-kit exercises check --part $part_id`.
6. Run `uv run course-kit scripts --part $part_id` to refresh the readable script.

$first_chapter_note
Keep the chapters already built ($built) unchanged unless this chapter requires a shared change.
The part-level fields of lesson.json (`title`, `short_title`, `teaching_sequence`,
`learning_outcomes`, `glossary`, `knowledge_check`, `next_preview`) must stay valid at all times:
extend them so they cover every chapter built so far (the part wrap-up step finalizes them).

$strategy_guide

$exercise_guide
