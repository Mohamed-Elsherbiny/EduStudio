"""Rebuild the Fluent drawings in ``src/course_kit/pictures/art`` from the pinned npm package.

Usage: python scripts/build_pictures.py [--package EXTRACTED_FOLDER]

``pictures/index.json`` names each picture and its source. Entries with ``"source": "own"`` are
original drawings, edited by hand and left alone here.
"""

import argparse
import io
import json
import re
import tarfile
import urllib.request
from pathlib import Path

VERSION = "1.2.6"
URL = f"https://registry.npmjs.org/@iconify-json/fluent-emoji-flat/-/fluent-emoji-flat-{VERSION}.tgz"
FOLDER = Path(__file__).resolve().parents[1] / "src/course_kit/pictures"


def icons(package):
    if package:
        return json.loads((package / "icons.json").read_text(encoding="utf-8"))["icons"]
    with urllib.request.urlopen(URL, timeout=60) as reply:
        archive = tarfile.open(fileobj=io.BytesIO(reply.read()))
    return json.load(archive.extractfile("package/icons.json"))["icons"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package", type=Path)
    source = icons(parser.parse_args().package)
    index = json.loads((FOLDER / "index.json").read_text(encoding="utf-8"))
    for name, entry in index["pictures"].items():
        if entry["source"] == "own":
            continue
        body = source[entry["source"]]["body"]
        if re.search("<(mask|filter|use|image)|Gradient", body):
            raise SystemExit(f"{name}: Manim cannot draw this artwork. Choose another source.")
        body = re.sub(r"<defs>.*?</defs>", "", body)
        body = re.sub(r' clip-path="[^"]*"', "", body)
        if entry.get("light"):  # nearly black artwork disappears on the video background
            body = re.sub("#(212121|402A32|321B41|533566)", "#B4ACBC", body)
        if entry.get("flip"):  # side views face right, the usual direction of motion
            body = f'<g transform="translate(32 0) scale(-1 1)">{body}</g>'
        svg = f'<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 32 32">{body}</svg>\n'
        (FOLDER / "art" / f"{name}.svg").write_text(svg, encoding="utf-8")


if __name__ == "__main__":
    main()
