## Task: revise chapter $chapter_id ($chapter_title) for the author's request

This folder is a private copy of the course: your changes are reviewed by the author (as a diff,
with the validation and test results) before anything reaches the course. The author asks:

<request>
$request
</request>

Chapter $chapter_id is in `content/$part_id/lesson.json` (objective: $objective), its narration in
`content/$part_id/narration/$chapter_id.json`, its scene `$scene_class` in `animations/$part_id.py`
and its activity `$activity_id` in the course package. Recorded sources: $sources.

Current validation problems of the course (fix those of this chapter if the request concerns them):

$diagnostics

$strategy_note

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

Change only what the request needs, in these places: $scope. Keep cue ids, chapter ids and file
names stable unless the request requires otherwise; keep the narration plain speakable prose. Do
not regenerate media (scripts, audio, videos): the author plans those after reviewing.
