## Task: visual review of chapter $chapter_id (draft render)

The factory rendered the draft video `assets/video/$part_id/$chapter_id.mp4`. These PNG frames
show the end of every narration cue (the static hold of each beat), in order:

$frames

The layout measured during the render has these problems (times are in the video). Fix each one:

$problems

View every frame (they are images; open them with your file viewing tool). Earlier notes were removed,
because they describe another render. Look for:

- text or formulas overlapping each other, a drawing or a plot, and arrows or lines running through text (compare the
  edges of every label with its neighbours);
- an object covering the origin, axes or arrows that the beat explains;
- content cut off at the frame edges or in the bottom caption band (below `CAPTION_SAFE_Y`), and text too
  small to read at 854x480;
- leftovers from a previous beat, such as a heading that no longer fits, and empty or nearly empty frames;
- frames with only text although the narration names a real object, and a dot, circle or box standing in for
  one (draw it from Manim shapes or with `self.picture(...)`, see `uv run course-kit pictures`);
- a view that contradicts the axes, such as a starboard arrow on a ship seen from the side;
- motion the narration describes but the scene does not show (read the scene code for this);
- labels missing from curves, colors used without a label, and text not in $language_name.

Fix `animations/$part_id.py` (and the narration only when a beat must change). If everything is fine,
change nothing there. Write `docs/reviews/${chapter_id}_frames.md` (create the folder if needed): one
section per frame, titled with its file name, that says what the frame shows and what you fixed. Describe
only what you see in the image.
