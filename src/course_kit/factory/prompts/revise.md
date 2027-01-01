## Task: revise the course after the author's review

The author reviewed the current state (outline, specification, built chapters, videos) and asks
for the following changes:

<feedback>
$feedback
</feedback>

Apply the feedback everywhere it matters: `docs/course_brief.md`, `docs/course_outline.json`
and `.md`, the specifications, and the chapters already built ($built): lesson content,
narration, scenes, activities, core code and tests. Keep chapter ids of built chapters stable
unless the feedback requires otherwise. Record the changes in `docs/decisions.md`.

When you create or change a scene, draw the real objects its narration names and animate them, instead of
using dots, circles or boxes. First use the entries marked `Manim drawing` in `uv run course-kit pictures`
(`self.picture("ship", height=1.8, label="...")`, movable pieces in `ship[0].parts`). Otherwise build the
object from several Manim shapes with named pieces. Use the other, ready-made pictures only for background things.
Lay out each beat so that nothing collides: labels beside their objects with `next_to`, no arrow through a
label, no object over the origin or axes it explains, and no heading left from an earlier beat. The factory
measures this. Choose the view that shows the axes: `self.picture("ship", view="above")` for heading, surge and
sway (starboard points down the screen), `view="behind"` for roll (`Rotate(ship, -angle)` rolls to starboard),
the side view for pitch. Group an object with its axes and rotate the group about its origin. Show the motion
the narration describes in every beat that describes one, with more than a fade.

Sources recorded for the built chapters (`sources` in lesson.json); read the ones the feedback
concerns before changing a chapter, and keep each chapter's `sources` up to date:

$chapter_sources
