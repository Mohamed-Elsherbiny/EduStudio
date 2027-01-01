"""The local Studio's command forms and their worker-side execution policy."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import NoReturn

from course_kit.orchestration.commands import course_groups, environment, has_own_environment

TITLE_PREFIX = "course-kit "
OPERATION = "cli_command"

_WRITE = ("subprocess", "write:outputs")
_MEDIA = ("subprocess", "write:build", "write:artifacts")
_PUBLISH = ("subprocess", "publish")
_JOB = ("subprocess", "job:control")
_CLI_ONLY = {
    "studio": "Launch or configure another Studio session in a terminal.",
    "new": "The factory creates a new course folder. Run it in your terminal, then register the resulting folder.",
    "revise": "The revision edits the course directly. Commit first, run it in your terminal and review the diff.",
}
POLICIES = {
    "validate": (), "check": ("subprocess",), "scripts": ("write:content",),
    "build": ("agent", "subprocess", "write:content", "write:artifacts", "git"),
    "progress": ("write:docs",), "deploy": (*_PUBLISH, "write:outputs"),
    "reuse-canva": _WRITE, "import-canva": _WRITE, "sync-canva": (*_PUBLISH, "write:outputs"),
    "storyboard": ("write:content",), "benchmark": (), "quality": (*_PUBLISH, "write:build"),
    "recovery snapshot": _WRITE, "recovery smoke": (*_PUBLISH, "write:outputs"),
    "migrate": ("write:content",), "handouts": _WRITE, "editions": _WRITE, "bundle": _WRITE, "site": _WRITE,
    "exercises check": ("course_code",), "exercises notebooks": _WRITE,
    "narrate setup": ("network", "synthesize"), "narrate status": (), "narrate lexicon": (),
    "narrate preview": ("synthesize", "write:build"), "narrate generate": (*_MEDIA, "synthesize"),
    "render": (*_MEDIA, "render"), "package": _MEDIA, "probe": (), "pictures": (), "frames": ("write:build",),
    "tools list": (), "tools describe": (), "tools run": _JOB,
    "jobs list": (), "jobs show": (), "jobs log": (), "jobs cancel": _JOB, "jobs resume": _JOB,
    "media plan": (), "media update": _JOB, "media host": _PUBLISH,
    "lesson": (*_PUBLISH, "write:outputs"),
    **dict.fromkeys(_CLI_ONLY, ()),
}  # fmt: skip

_GROUPS = {
    **dict.fromkeys(("render", "package", "probe", "frames", "quality"), "render"),
    **dict.fromkeys(("narrate setup", "narrate preview", "narrate generate"), "narration"),
}
_RELATED_FOLDERS = {("editions", "french"), ("deploy", "lesson")}


class _FormParser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        raise ValueError(message)


def _parsers(root: Path | None):
    from course_kit.authoring.project import CourseContentError, read_course
    from course_kit.cli import build_parser

    try:
        parts = list(read_course(root).parts) if root else []
    except CourseContentError:
        # Leave part IDs as text so a broken manifest can still be validated.
        parts = []

    def leaves(parser, prefix="", summary=""):
        for action in parser._actions:
            if isinstance(action, argparse._SubParsersAction):
                summaries = {choice.dest: choice.help for choice in action._choices_actions}
                for name, child in action.choices.items():
                    yield from leaves(child, (prefix + " " + name).strip(), summaries.get(name, ""))
                return
        yield prefix, (parser, summary)

    return dict(leaves(build_parser(parser_class=_FormParser, parts=parts)))


def _fields(parser):
    for action in parser._actions:
        if not isinstance(action, argparse._HelpAction):
            yield action


def _kind(action) -> str:
    if action.nargs == 0:
        return "switch" if len(action.option_strings) > 1 else "flag"
    if action.nargs in ("+", "*") or isinstance(action, argparse._AppendAction):
        return "list"
    return "choice" if action.choices else "text"


def catalog(root: Path | None) -> list[dict]:
    return [
        {
            "name": name,
            "summary": summary,
            "terminal": _CLI_ONLY.get(name, ""),
            "fields": [
                {
                    "name": action.dest,
                    "label": " / ".join(action.option_strings) or action.dest,
                    "kind": _kind(action),
                    "choices": list(action.option_strings if _kind(action) == "switch" else action.choices or ()),
                    "required": action.required,
                    "help": action.help or "",
                    "default": str(action.default) if action.default is not None and action.nargs != 0 else "",
                }
                for action in _fields(parser)
            ],
        }
        for name, (parser, summary) in _parsers(root).items()
    ]


@dataclass(frozen=True)
class Invocation:
    arguments: list[str]
    terminal: str
    related: tuple[Path, ...] = ()


def _text(value: object, label: str) -> str:
    if not isinstance(value, str) or not value.strip() or any(c in value for c in "\0\r\n"):
        raise ValueError(f"Enter a non-empty value for {label}.")
    return value


def _argv(parser, values: dict) -> list[str]:
    fields = {action.dest: action for action in _fields(parser)}
    if set(values) - fields.keys():
        raise ValueError("The command form contains an unknown field.")
    options, positional = [], []
    for name, action in fields.items():
        if name not in values:
            continue
        value = values[name]
        kind, names = _kind(action), action.option_strings
        if kind == "flag":
            if value is not True:
                raise ValueError(f"Invalid flag: {names[0]}.")
            options.append(names[0])
        elif kind == "switch":
            if value not in names:
                raise ValueError(f"Invalid switch: {names[0]}.")
            options.append(value)
        elif kind == "list":
            if not isinstance(value, list) or not 1 <= len(value) <= 100:
                raise ValueError(f"Enter one to 100 values for {name}.")
            items = [_text(item, name) for item in value]
            if not names:
                positional.extend(items)
            elif isinstance(action, argparse._AppendAction):
                options.extend(f"{names[0]}={item}" for item in items)
            else:
                if any(item.startswith("-") for item in items):
                    raise ValueError(f"Values for {names[0]} cannot start with '-'.")
                options.extend([names[0], *items])
        elif names:
            options.append(f"{names[0]}={_text(value, name)}")
        else:
            positional.append(_text(value, name))
    return [*options, *(["--", *positional] if positional else [])]


def _is_local(root: Path, value: str | Path) -> bool:
    path = root / value
    return path.resolve().is_relative_to(root)


def _terminal(root: Path, name: str, args, paths: dict, related: set[Path]) -> str:
    if reason := _CLI_ONLY.get(name):
        return reason
    if name not in POLICIES:
        return "This command has not been enabled for browser execution."
    if name == "build" and (args.open or args.agent not in (None, "copilot") or args.agent_command):
        return "Use your terminal to launch the course app or run a custom agent."
    if name == "deploy" and args.action == "database":
        return "Database configuration uses private credentials. Run this command in your terminal."
    if name == "deploy" and args.action == "publish" and args.approve:
        return "Review and publish the outgoing Git commits in your terminal."
    if name == "handouts" and args.keys:
        return "Instructor keys must be exported outside the course. Run this command in your terminal."
    if getattr(args, "course", None) and (root / args.course).resolve() != root:
        return "Select the intended course folder in Studio, or run the command in your terminal."
    for field, path_list in paths.items():
        for path in path_list:
            target = (root / path).resolve()
            if (name, field) in _RELATED_FOLDERS and target in related and (target / "content/course.json").is_file():
                continue
            if not target.is_relative_to(root):
                return "This path is outside the selected course. Run the command in your terminal."
    if name == "tools run":
        for pair in args.arg or ():
            key, _, value = pair.partition("=")
            if key.replace("-", "_") == "file" and not _is_local(root, value):
                return "This tool's input is outside the selected course. Run it in your terminal."
    if name == "jobs log" and args.step and not re.fullmatch(r"[\w.-]{1,240}", args.step):
        raise ValueError("Enter a step ID, not a path.")
    if name == "jobs resume":
        from course_kit.orchestration import job_plan

        plan = job_plan(root, args.job_id)
        if plan.root != root or plan.compute_digest() != plan.digest:
            raise ValueError("The saved job does not match the selected course or its plan.")
        if any(step.kind == "operation" and step.tool != OPERATION for step in plan.steps):
            return "Review and resume this operation in your terminal."
    return ""


def prepare(root: Path, name: str, values: dict, *, related: set[Path] | None = None) -> Invocation:
    command = _parsers(root).get(name)
    if command is None:
        raise ValueError("Choose a course-kit command from the list.")
    parser, _ = command
    argv = _argv(parser, values)
    try:
        args = parser.parse_args(argv)
    except argparse.ArgumentError as exc:
        raise ValueError(str(exc)) from exc
    for field in ("part", "chapter") if name != "recovery smoke" else ():
        value = getattr(args, field, None)
        for item in value if isinstance(value, list) else [value]:
            if item and (item in (".", "..") or "/" in item or "\\" in item):
                raise ValueError(f"Enter a {field} ID, not a path.")
    paths = {}
    for action in _fields(parser):
        if action.type is Path and (action.dest in values or name in ("reuse-canva", "lesson")):
            if name == "lesson" and action.dest == "output" and args.action != "create":
                continue
            value = getattr(args, action.dest, None)
            if value:
                paths[action.dest] = value if isinstance(value, list) else [value]
    used = {
        (root / path).resolve() for field, items in paths.items() if (name, field) in _RELATED_FOLDERS for path in items
    } & (related or set())
    return Invocation([*name.split(), *argv], _terminal(root, name, args, paths, used), tuple(sorted(used)))


def build_inputs(root: Path) -> dict:
    """Fingerprint the outline, converted sources and settings that Copilot will use."""
    outline = root / "docs/course_outline.json"
    if not outline.is_file() or outline.resolve() != outline:
        raise ValueError("Review and save a factory outline before building.")
    state = root / "build/factory/state.json"
    if state.resolve() != state:
        raise ValueError("Use a regular factory state file.")
    config = json.loads(state.read_text(encoding="utf-8")).get("config", {}) if state.is_file() else {}
    if not isinstance(config, dict) or config.get("agent") not in (None, "", "copilot") or config.get("agent_command"):
        raise ValueError("Review custom agent configuration and run course-kit build in a terminal.")
    model = config.get("model") or "Configured default"
    if not isinstance(model, str) or not re.fullmatch(r"[A-Za-z0-9._:/ -]{1,120}", model):
        raise ValueError("Review model configuration and run course-kit build in a terminal.")
    sources = root / "sources"
    if sources.resolve() != sources:
        raise ValueError("Use regular course source files.")
    files = [outline, *sorted(sources.rglob("*"))]
    if len(files) > 2000:
        raise ValueError("Review this large source collection and run course-kit build in a terminal.")
    digest = hashlib.sha256(json.dumps(config, sort_keys=True).encode())
    total, count = 0, 0
    for path in files:
        if path.resolve() != path:
            raise ValueError("Use regular course source files.")
        if not path.is_file():
            continue
        count += 1
        file_digest = hashlib.sha256()
        with path.open("rb") as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                total += len(block)
                if total > 256 * 1024**2:
                    raise ValueError("Review this large source collection and run course-kit build in a terminal.")
                file_digest.update(block)
        digest.update(path.relative_to(root).as_posix().encode() + b"\0" + file_digest.digest())
    return {
        "provider": "GitHub Copilot",
        "model": model,
        "input_files": count,
        "input_digest": digest.hexdigest(),
        "notice": "Course material may be sent to Copilot and may consume your allowance.",
    }


def effects_for(arguments: dict) -> tuple[str, ...]:
    effects = POLICIES[arguments["name"]]
    if arguments["build_digest"] and "agent" not in effects:
        effects = (*effects, "agent")
    if arguments["values"].get("overwrite_recordings"):
        return (*effects, "overwrite_recordings")
    return effects


def reviewed_build(root: Path, name: str, values: dict) -> dict | None:
    if name == "build" or (name == "tools run" and values.get("name") == "factory_build" and values.get("approve")):
        return build_inputs(root)
    if name == "jobs resume":
        from course_kit.orchestration import job_plan

        if any(step.kind == "tool" and step.tool == "factory_build" for step in job_plan(root, values["job_id"]).steps):
            return build_inputs(root)
    return None


def _approved_invocation(root: Path, arguments: dict) -> Invocation:
    name, values = arguments["name"], arguments["values"]
    invocation = prepare(root, name, values, related={Path(path) for path in arguments["related"]})
    if invocation.terminal:
        raise ValueError(invocation.terminal)
    build = reviewed_build(root, name, values)
    if (build["input_digest"] if build else "") != arguments["build_digest"]:
        raise ValueError("The reviewed build inputs changed. Prepare and approve a new preview.")
    return invocation


def check(root: Path, arguments: dict) -> list[str]:
    if (
        set(arguments) != {"name", "values", "build_digest", "related"}
        or not isinstance(arguments["name"], str)
        or not isinstance(arguments["values"], dict)
        or not isinstance(arguments["build_digest"], str)
        or not isinstance(arguments["related"], list)
        or not all(isinstance(path, str) for path in arguments["related"])
    ):
        return ["Invalid command form."]
    try:
        _approved_invocation(root, arguments)
    except ValueError as exc:
        return [str(exc)]
    return []


def run(ctx) -> dict:
    name = ctx.arguments["name"]
    invocation = _approved_invocation(ctx.root, ctx.arguments)
    # Nested job commands must use the same engine as the Studio worker.
    if name == "build" or name.split()[0] in ("jobs", "tools", "media") or not has_own_environment(ctx.root):
        argv = [sys.executable, "-m", "course_kit.cli"]
    else:
        group = _GROUPS.get(name)
        groups = ["--group", group] if group and group in course_groups(ctx.root) else []
        argv = ["uv", "run", "--frozen", *groups, "course-kit"]
    code = ctx.run([*argv, *invocation.arguments], cwd=ctx.root, env={**environment(ctx.root), "PYTHONUNBUFFERED": "1"})
    awaiting_approval = code == 3 and name in ("media update", "tools run")
    return {
        "ok": code == 0 or awaiting_approval,
        "exit_code": code,
        "message": "Review the plan printed below." if awaiting_approval else f"Command exited {code}.",
    }
