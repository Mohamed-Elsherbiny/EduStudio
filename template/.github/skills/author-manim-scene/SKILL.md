---
name: author-manim-scene
description: "Write or fix a Manim Community Edition chapter scene that is timed by narration cues (course_kit NarratedScene): layout, equations, data from the shared core, cue blocks, captions-safe area. Use when creating, animating, or debugging a chapter video scene."
---

# Author a narrated Manim scene

Scenes live in `animations/<part>.py`, one class per chapter, named as `scene_class` in
`lesson.json`. Shared course helpers (color meanings, diagrams, `use_experiment`) live in
`animations/common.py`; generic helpers come from `course_kit.video.scene`.

## Pattern

```python
class PartNScene(NarratedScene):  # in animations/<part>.py; sets part_id once
    part_id = "<part>"


class FitTheModel(PartNScene):
    chapter_id = "P0NS03"

    def construct(self):
        self.add(self.chapter_title())
        data = self.use_experiment(cfg)  # same generator and seed as the app; recorded
        fit = standard_fit(data)  # compute everything before animating
        eq, parts = named_tex(("lhs", r"y ="), ("gain", "K"), ("u", "u"), size=40)
        parts["gain"].set_color(UNKNOWN)
        with self.cue("c01"):  # lasts as long as the cue's audio
            self.play(Write(eq), run_time=1.2)
        ship = self.picture("ship", height=1.6, label="vessel").to_edge(LEFT)
        with self.cue("c02"):  # the narration says "the vessel moves east"
            self.play(DrawBorderThenFill(ship), run_time=0.8)
            self.play(ship.animate.shift(RIGHT * 4), run_time=2.2)
```

## Rules

- Every cue in the narration JSON is used exactly once, in order; animation inside a cue should
  finish before its speech does (the cue waits for the audio, not the other way round).
- `prose()` for words, `MathTex`/`named_tex` for math; refer to equation parts by name.
- Keep everything above `CAPTION_SAFE_Y` (−2.9); the player draws captions below it. Keep the
  chapter title top-left; avoid text smaller than about 18 px at 1080p.
- Data come only from the course's core/glue modules; record each dataset with
  `use_experiment` / `record_experiment` so tests can match it with the app.
- Never fit, optimize or simulate per frame; clear updaters at the end of their beat.
- Draw what the narration names and animate it. Never let a dot, circle or plain box stand in for a
  vehicle, person, device or place. Choose in this order:
  1. `self.picture("car", height=1.8, label="...")` for the entries that `uv run course-kit pictures`
     marks as `Manim drawing`. `car[0].parts["wheels"]` are its movable pieces, and
     `travel(car, RIGHT * 3)` from `course_kit.video.drawings` drives it with rolling wheels.
  2. Your own drawing from several Manim shapes: a function in `animations/common.py` that returns a
     `VGroup` with named pieces. Do this for main objects, moving parts and exact geometry.
  3. The other, ready-made pictures in that list, for background things only.
- Bring drawings in with `Create` or `DrawBorderThenFill`. Vehicles face right; `.flip()` turns them.
- Choose the view that shows the axes: `view="above"` for heading (starboard points down the screen),
  `view="behind"` for roll, the side view for pitch. Group an object with its axes and rotate them together.
- Show the motion the narration describes, with more than a fade. Keep labels beside their objects, and
  arrows out of the labels. Remove a heading when its beat ends.
- Original drawings only; one meaning per accent color and a label or marker besides color.

## Check

```powershell
uv run course-kit render --part <part> --chapter <id>                 # draft 854x480@15 + package
uv run course-kit frames assets/video/<part>/<id>.mp4 5 20 40 60      # PNGs in build/frames
uv run course-kit quality --part <part> --chapter <id>                # overlaps, crossed labels, clipping
```

Look at the frames (overlaps, clipping, text over the caption area, unreadable labels) before
rendering the final quality.
