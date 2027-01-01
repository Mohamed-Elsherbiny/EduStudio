"""Timestamped, local visual checks. Coordinates are normalized from the top left."""

import json
from itertools import combinations

from course_kit._atomic import write_text_atomic
from course_kit.authoring.artifacts import captions_match, read_timing, timing_mismatches
from course_kit.registry import load_part, project_root
from course_kit.storyboard import DEFAULT_STYLE


def luminance(color):
    rgb = [int(color[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    values = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in rgb]
    return sum(a * b for a, b in zip(values, (0.2126, 0.7152, 0.0722), strict=True))


def caption_bounds(style=None):
    """Use the same exact caption rectangle with or without a storyboard."""
    if style is None:
        style = DEFAULT_STYLE
    width, height = style["canvas"]
    x, y, w, h = style["captions"]
    return [x / width, y / height, (x + w) / width, (y + h) / height]


def _measured(sample):
    extra = (sample.get("strokes", ()), sample.get("pictures", ()))  # absent in older timing files
    return geometry(sample["objects"], sample["background"], sample["captions"], *extra)


def _inner(box):
    """A text box without its margins, so that touching the edge is fine."""
    x0, y0, x1, y1 = box
    dx, dy = 0.06 * (x1 - x0), 0.2 * (y1 - y0)
    return x0 + dx, y0 + dy, x1 - dx, y1 - dy


def _covered(box, outline):
    """The share of a text box inside the convex outline of a picture."""
    x0, y0, x1, y1 = box
    points = outline
    for axis, limit, sign in ((0, x0, 1), (0, x1, -1), (1, y0, 1), (1, y1, -1)):
        kept = []
        for a, b in zip(points, points[1:] + points[:1], strict=True):
            da, db = sign * (a[axis] - limit), sign * (b[axis] - limit)
            if da >= 0:
                kept.append(a)
            if da * db < 0:
                t = da / (da - db)
                kept.append([a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])])
        points = kept
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(points, points[1:] + points[:1], strict=True))
    size = (x1 - x0) * (y1 - y0)
    return abs(area) / 2 / size if size > 0 else 0


def _crosses(stroke, box):
    """Whether a straight stroke runs through a text box."""
    x0, y0, x1, y1 = _inner(box)
    enter, leave = 0.0, 1.0
    for start, end, low, high in ((stroke[0], stroke[2], x0, x1), (stroke[1], stroke[3], y0, y1)):
        if abs(end - start) < 1e-9:
            if not low < start < high:
                return False
            continue
        a, b = sorted(((low - start) / (end - start), (high - start) / (end - start)))
        enter, leave = max(enter, a), min(leave, b)
    return enter < leave


def geometry(objects, background, captions=None, strokes=(), pictures=()):
    if captions is None:
        captions = caption_bounds()

    def intersection(a, b):
        return max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(0, min(a[3], b[3]) - max(a[1], b[1]))

    for i, obj in enumerate(objects):
        box = obj["box"]
        if min(box) < -0.001 or max(box) > 1.001:
            yield "clipping", str(i)
        if intersection(box, captions) > 0:
            yield "captions", str(i)
        if obj["size"] < 18:
            yield "small_type", str(i)
        a, b = sorted([luminance(background), luminance(obj["color"])])
        if (b + 0.05) / (a + 0.05) < 3:
            yield "contrast", str(i)
        if any(_crosses(stroke, box) for stroke in strokes):
            yield "crossed", str(i)
        for picture in pictures:
            if picture["id"] != obj.get("picture") and _covered(box, picture["outline"]) > 0.01:
                yield "covered", str(i)
                break
    for (i, a), (j, b) in combinations(enumerate(objects), 2):
        a, b = a["box"], b["box"]
        if intersection(a, b) > 0.15 * min(intersection(a, a), intersection(b, b)):
            yield "overlap", f"{i},{j}"


def strokes(scene):
    """Arrows and straight lines outside axes, as normalized ``[x0, y0, x1, y1]``."""
    from manim import Line, NumberLine
    from manim.mobject.graphing.coordinate_systems import CoordinateSystem

    def lines(obj):
        if isinstance(obj, (NumberLine, CoordinateSystem)):
            return
        if isinstance(obj, Line):
            yield obj
            return
        for child in obj.submobjects:
            yield from lines(child)

    w, h = scene.camera.frame_width, scene.camera.frame_height
    result = []
    for group in scene.mobjects:
        for line in lines(group):
            if line.has_points() or line.submobjects:
                (ax, ay, _), (bx, by, _) = line.get_start(), line.get_end()
                result.append([round(float(v), 5) for v in (0.5 + ax / w, 0.5 - ay / h, 0.5 + bx / w, 0.5 - by / h)])
    return result


def outlines(scene):
    """The convex outline of every ``NarratedScene.picture`` on screen, in normalized coordinates."""
    import numpy as np
    from scipy.spatial import ConvexHull, QhullError

    w, h = scene.camera.frame_width, scene.camera.frame_height
    result = {}
    for group in scene.mobjects:
        for obj in group.get_family():
            key = getattr(obj, "picture_id", None)
            if key is None:
                continue
            points = np.vstack([obj.get_all_points(), np.empty((0, 3))])[:, :2]
            try:
                points = points[ConvexHull(points).vertices]
            except (QhullError, ValueError):  # nothing drawn yet, or shrunk to a line
                continue
            result[key] = [[round(float(0.5 + x / w), 4), round(float(0.5 - y / h), 4)] for x, y in points]
    return [dict(id=key, outline=outline) for key, outline in result.items()]


def capture(scene):
    from manim import MathTex, Text

    def labels(obj):
        if isinstance(obj, (Text, MathTex)):
            yield obj
        else:
            for child in obj.submobjects:
                yield from labels(child)

    w, h = scene.camera.frame_width, scene.camera.frame_height
    result = []
    for group in scene.mobjects:
        for obj in labels(group):
            if obj.width <= 0 or obj.height <= 0:
                continue
            x, y, _ = obj.get_center()
            owner = getattr(obj, "picture_label", None)
            result.append(
                dict(
                    **({} if owner is None else {"picture": owner}),
                    box=[
                        round(v, 5)
                        for v in (
                            0.5 + (x - obj.width / 2) / w,
                            0.5 - (y + obj.height / 2) / h,
                            0.5 + (x + obj.width / 2) / w,
                            0.5 - (y - obj.height / 2) / h,
                        )
                    ],
                    size=round(float(obj.font_size), 2),
                    color=obj.get_color().to_hex(),
                    text=str(getattr(obj, "original_text", None) or getattr(obj, "tex_string", ""))[:60],
                )
            )
    return result


def inspect(timing, exceptions=None):
    findings = []
    exceptions = exceptions or {}
    for cue in timing["cues"]:
        key = cue["cue"]

        def add(kind, detail, at=cue["start"], key=key):
            identifier = f"{key}/{kind}/{detail}"
            reason = exceptions.get(identifier)
            if reason is not None and (not isinstance(reason, str) or not reason.strip()):
                raise ValueError(f"Explain exception {identifier}")
            findings.append(dict(cue=key, seconds=round(at, 3), issue=kind, detail=detail, exception=reason))

        duration = cue["end"] - cue["start"]
        if duration <= 0 or len(cue["text"].split()) > duration * 3:
            add("pace", "over 180 words per minute")
        if (cue.get("audio_duration_s") or 0) > duration + 0.05:
            add("speech", "audio overruns cue")
        if not cue.get("layout"):
            add("unmeasured", "render again for geometry")
        seen = set()
        for sample in cue.get("layout", []):
            for issue in _measured(sample):
                if issue not in seen:
                    add(*issue, at=sample["time"])
                    seen.add(issue)
    return findings


PROBLEMS = {
    "overlap": "{} overlap",
    "crossed": "a line or arrow runs through {}",
    "covered": "a picture overlaps {}",
    "clipping": "{} is cut off at the frame edge",
    "captions": "{} is in the caption area",
    "small_type": "{} is too small to read",
    "contrast": "{} has too little contrast with the background",
}


def layout_problems(timing, exceptions=None):
    """Layout problems a viewer has time to notice, named by their text. Short fades are left out."""
    exceptions = exceptions or {}
    lines = []
    for cue in timing["cues"]:
        samples = cue.get("layout", [])
        seen = {}
        for number, sample in enumerate(samples):
            found = _measured(sample)
            for kind, detail in found:
                if exceptions.get(f"{cue['cue']}/{kind}/{detail}"):
                    continue
                names = [sample["objects"][int(i)].get("text") or "a label" for i in detail.split(",")]
                seen.setdefault((kind, " and ".join(f'"{n}"' for n in names)), []).append(number)
        for (kind, names), at in seen.items():
            if len(at) >= 3 or at[-1] == len(samples) - 1:
                lines.append(f"{cue['cue']}, {samples[at[0]]['time']:.1f} s: {PROBLEMS[kind].format(names)}")
    return lines


def audit(root, chapter):
    import av

    timing = read_timing(chapter.timing_path)
    folder = root / "build/quality" / chapter.part_id / chapter.id
    folder.mkdir(parents=True, exist_ok=True)
    exception_path = root / "content" / chapter.part_id / "quality" / f"{chapter.id}.json"
    exceptions = json.loads(exception_path.read_text(encoding="utf-8")) if exception_path.exists() else {}
    if not isinstance(exceptions, dict):
        raise ValueError("Expected an object of quality exceptions")
    problems = inspect(timing, exceptions)

    def issue(kind, detail):
        problems.append(dict(cue=None, seconds=0, issue=kind, detail=detail, exception=None))

    for mismatch in timing_mismatches(chapter, timing):
        issue("stale", str(mismatch))
    if not captions_match(chapter, timing):
        issue("captions", "Regenerate WebVTT")
    for key in chapter.experiments:
        if not timing.get("experiments", {}).get(key):
            issue("experiment", key)
    targets = []
    for cue in timing["cues"]:
        for label, f in (("start", 0.05), ("motion", 0.5), ("end", 0.95)):
            targets.append((cue["start"] + f * (cue["end"] - cue["start"]), cue["cue"], label))
    frames = []
    with av.open(str(chapter.video_path)) as video:
        stream = video.streams.video[0]
        if (stream.width, stream.height) != (timing["pixel_width"], timing["pixel_height"]):
            issue("resolution", "Video dimensions differ from timing")
        if timing.get("narrated") and not video.streams.audio:
            issue("speech", "No audio track")
        for frame in video.decode(video=0):
            if frame.time is None:
                continue
            while len(frames) < len(targets) and frame.time >= targets[len(frames)][0]:
                _, cue, label = targets[len(frames)]
                name = f"{len(frames):04d}-{label}.png"
                frame.to_image().save(folder / name)
                frames.append(dict(cue=cue, seconds=round(frame.time, 3), phase=label, file=name))
            if len(frames) == len(targets):
                break
    if len(frames) != len(targets):
        issue("duration", "Missing video frames")
    report = {"chapter": chapter.id, "frames": frames, "findings": problems}
    write_text_atomic(folder / "report.json", json.dumps(report, indent=2))
    return report


def command(args):
    try:
        chapter = load_part(args.part).chapter(args.chapter)
        if args.reviewer:
            from course_kit.factory.teaching import review

            if not args.model:
                raise ValueError("Choose a vision model with --model.")
            print(
                review(
                    project_root(),
                    chapter,
                    args.reviewer,
                    args.model,
                    args.endpoint,
                    rounds=args.rounds,
                    ceiling=args.call_cents,
                    budget=args.budget_cents,
                )
            )
            return 0
        report = audit(project_root(), chapter)
        count = sum(not r["exception"] for r in report["findings"])
        print(f"{len(report['frames'])} frames, {count} open findings in build/quality/{args.part}/{args.chapter}")
        return int(bool(count))
    except (OSError, ValueError, KeyError, ImportError, RuntimeError) as error:
        print(f"Quality check failed. Install the render extra and package the chapter. {error}")
        return 1


def add_parsers(sub):
    p = sub.add_parser("quality", help="Sample packaged video and check recorded scene geometry")
    p.add_argument("--part", required=True)
    p.add_argument("--chapter", required=True)
    p.add_argument("--reviewer", choices=["local", "compatible"], help="Send sampled frames and narration for review")
    p.add_argument("--model")
    p.add_argument("--endpoint")
    p.add_argument("--rounds", type=int, default=1)
    p.add_argument("--call-cents", type=int, default=0)
    p.add_argument("--budget-cents", type=int, default=0)
    p.set_defaults(func=command)
