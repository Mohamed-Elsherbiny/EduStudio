"""``edustudio`` / ``course-kit``: one command line for authoring a course.

Build a course from source material (needs the ``factory`` extra and the GitHub Copilot CLI):
    edustudio new MATERIALS [COURSE_DIR] [--lang en|fr]   scaffold + outline + first chapter
    edustudio revise "feedback"                           apply the author's feedback
    edustudio build [--limit N] [--quality final]         every remaining chapter and part (resumable)
    edustudio progress                                    factory state and report

Author and publish (run inside a course, or set COURSE_ROOT):
    edustudio studio [--course DIR ...] [--port 8601] [--edit] [--library DIR]   React + FastAPI Studio
    edustudio check                                       environment report
    edustudio validate                                    content checks (lessons, questions, narration, scenes)
    edustudio scripts [--part ID]                         readable narration scripts
    edustudio exercises check|notebooks ...               coding exercise checks and Jupyter notebooks
    edustudio narrate setup|status|lexicon|preview|generate ...
    edustudio render|package|probe|frames ...             Manim rendering and video packaging
    edustudio media plan|update ...                       incremental media builds
    edustudio pictures [WORD]                             objects a scene can draw (car, ship, person)
    edustudio tools list|describe|run ...                 educational tool registry
    edustudio jobs list|show|log|cancel|resume ...        approved background jobs
    edustudio deploy|static-site|handouts|editions|distribution ...   packaging and publishing
    edustudio visuals|canva|storyboard|benchmark|quality|recovery|migrate|lesson ...

Every course command reads the course from ``content/course.json``.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from course_kit.registry import available_parts, parts_if_in_course


def cmd_scripts(args) -> int:
    from course_kit.scripts_md import write_scripts

    for part_id in [args.part] if args.part else list(available_parts()):
        for p in write_scripts(part_id):
            print(p)
    return 0


def _prog_name() -> str:
    name = Path(sys.argv[0]).name if sys.argv else ""
    return name if name in {"edustudio", "course-kit"} else "edustudio"


def build_parser(
    *, parser_class: type[argparse.ArgumentParser] = argparse.ArgumentParser, parts: list[str] | None = None
) -> argparse.ArgumentParser:
    from course_kit import (
        benchmark,
        canva_sync,
        check_cli,
        deploy_cli,
        distribution,
        editions,
        exercises_cli,
        handouts,
        jobs_cli,
        lesson_builder,
        media_cli,
        migrate,
        narrate_cli,
        pictures,
        quality,
        recovery,
        render_cli,
        static_site,
        storyboard,
        tools_cli,
        validate,
        visuals,
    )
    from course_kit.factory import commands as factory_commands
    from course_kit.studio import launch as studio_launch

    ap = parser_class(prog=_prog_name(), description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    if parts is None:
        parts = parts_if_in_course()
    sub = ap.add_subparsers(dest="command", required=True)
    factory_commands.add_parsers(sub)
    check_cli.add_parsers(sub)
    deploy_cli.add_parsers(sub)
    visuals.add_parsers(sub)
    canva_sync.add_parsers(sub)
    storyboard.add_parsers(sub)
    pictures.add_parsers(sub)
    benchmark.add_parsers(sub)
    quality.add_parsers(sub)
    recovery.add_parsers(sub)
    migrate.add_parsers(sub)
    handouts.add_parsers(sub)
    editions.add_parsers(sub)
    distribution.add_parsers(sub)
    validate.add_parsers(sub)
    p = sub.add_parser("scripts", help="write readable narration scripts from the content JSON")
    p.add_argument("--part", choices=parts or None, help="default: every part")
    p.set_defaults(func=cmd_scripts)
    exercises_cli.add_parsers(sub)
    narrate_cli.add_parsers(sub, parts=parts)
    render_cli.add_parsers(sub, parts=parts)
    tools_cli.add_parsers(sub)
    jobs_cli.add_parsers(sub)
    media_cli.add_parsers(sub)
    studio_launch.add_parsers(sub)
    lesson_builder.add_parsers(sub)
    static_site.add_parsers(sub)
    return ap


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        # Phoneme markup and typographic characters must not crash legacy Windows consoles.
        stream.reconfigure(errors="backslashreplace")
    args = build_parser().parse_args(sys.argv[1:] if argv is None else argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
