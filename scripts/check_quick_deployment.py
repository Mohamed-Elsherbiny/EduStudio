"""Rehearse a fresh silent Quick render through an extracted Community Cloud package."""

import io
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from zipfile import ZipFile

from streamlit.testing.v1 import AppTest

from course_kit.authoring.artifacts import captions_match, read_timing, timing_mismatches
from course_kit.lesson_builder import create
from course_kit.registry import course_context, load_part
from course_kit.studio.delivery import package

EXAMPLE = {
    "title": "Steady speed",
    "goal": "Find distance from a steady speed and travel time.",
    "question": "How far does a train travel at 2 m/s for 3 s?",
    "answer": "6 m",
    "alternative": "5 m",
    "feedback": "Multiply speed by time: 2 m/s for 3 s gives 6 m.",
}


def main():
    with tempfile.TemporaryDirectory() as folder:
        root = create(
            dict(
                EXAMPLE,
                cues=[
                    {"text": "A train moves at two metres per second.", "pause": 1.0},
                    {"text": "After three seconds it has travelled six metres.", "pause": 1.0},
                ],
            ),
            Path(folder),
        )
        subprocess.run(
            [sys.executable, "-m", "course_kit.cli", "render", "--part", "part01", "--chapter", "S01"],
            cwd=root,
            env=dict(os.environ, COURSE_ROOT=str(root)),
            check=True,
            timeout=180,
        )
        with course_context(root):
            original = load_part("part01").chapter("S01")
            source_timing = read_timing(original.timing_path)
            assert not timing_mismatches(original, source_timing)
        dest = Path(folder) / "deployment"
        with ZipFile(io.BytesIO(package(root))) as archive:
            archive.extractall(dest)
        with course_context(dest):
            ch = load_part("part01").chapter("S01")
            timing = read_timing(ch.timing_path)
            assert ch.video_path.stat().st_size > 0 and captions_match(ch, timing) and source_timing == timing
        app = AppTest.from_file(str(dest / "cloud/streamlit_app.py"), default_timeout=30).run()
        assert not app.exception and not any(r.key == "course_role" for r in app.radio)
        app.radio(key="nav_page_part01").set_value("S01").run()
        assert not app.exception and app.get("video") and app.text_area
        print("Quick lesson → Manim → captions → deployment ZIP → guest player passed")


if __name__ == "__main__":
    main()
