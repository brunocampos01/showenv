"""Command line entry point: ``showenv [PATH] [options]``."""

from __future__ import annotations

import argparse
import glob
import json
import sys
from dataclasses import asdict
from pathlib import Path

from rich.console import Console
from rich.markup import escape

from showenv import __version__
from showenv.render import TAGLINE, format_text, render
from showenv.report import ProbeError, collect_report
from showenv.tree import format_tree, scan_tree

CONFIG_FILE = "config_env.txt"
STRUCTURE_FILE = "structure_project.txt"
DEFAULT_MAX_DEPTH = 3


def _depth(value: str) -> int:
    depth = int(value)
    if depth < 0:
        raise argparse.ArgumentTypeError(f"must be 0 or more, not {depth}")
    return depth


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="showenv", description=TAGLINE)
    parser.add_argument(
        "path", nargs="?", default=".", help="project folder to inspect (default: current folder)"
    )
    parser.add_argument(
        "-o",
        "--output-dir",
        type=Path,
        metavar="DIR",
        help=f"where to save {CONFIG_FILE} and {STRUCTURE_FILE} (default: the project folder)",
    )
    parser.add_argument(
        "--stdout", action="store_true", help="only print the report; save no files"
    )
    parser.add_argument("--json", action="store_true", help="print the report as JSON")
    parser.add_argument(
        "--python",
        metavar="PATH",
        help="interpreter to inspect (default: the active virtualenv, then one inside "
        "the project, then the one running showenv)",
    )
    parser.add_argument(
        "-L",
        "--max-depth",
        type=_depth,
        default=DEFAULT_MAX_DEPTH,
        metavar="N",
        help=f"folder levels to show in the structure (default: {DEFAULT_MAX_DEPTH}; 0 = no limit)",
    )
    parser.add_argument(
        "-I",
        "--exclude",
        action="append",
        default=[],
        metavar="PATTERN",
        help="leave matching names out of the structure; a leading / matches from the "
        "project root (repeatable)",
    )
    parser.add_argument("--no-tree", action="store_true", help="skip the project structure")
    parser.add_argument("-q", "--quiet", action="store_true", help="hide the banner")
    parser.add_argument("-V", "--version", action="version", version=f"showenv {__version__}")
    return parser


def _own_files(root: Path, output_dir: Path) -> list[str]:
    """Exclude patterns for previous reports, so the structure doesn't list them."""
    try:
        rel = output_dir.resolve().relative_to(root).as_posix()
    except ValueError:
        return []
    # escaped: a folder named "[draft]" is a literal name, not a pattern
    prefix = "/" if rel == "." else f"/{glob.escape(rel)}/"
    return [prefix + CONFIG_FILE, prefix + STRUCTURE_FILE]


def main(argv: list[str] | None = None) -> int:
    try:
        args = build_parser().parse_args(argv)
    except SystemExit as exc:  # --help, --version and usage errors
        return exc.code if isinstance(exc.code, int) else 0

    # File names can hold characters a legacy console or pipe can't encode:
    # print "?" for them rather than crash.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")

    err = Console(stderr=True)
    root = Path(args.path).resolve()
    if not root.is_dir():
        err.print(f"[bold red]error:[/] {escape(args.path)} is not a folder")
        return 2
    output_dir = (args.output_dir or root).resolve()

    try:
        report = collect_report(root, python=args.python)
    except ProbeError as exc:
        err.print(f"[bold red]error:[/] {escape(str(exc))}")
        return 1

    tree = None
    if not args.no_tree:
        tree = scan_tree(
            root,
            max_depth=args.max_depth or None,
            exclude=[*args.exclude, *_own_files(root, output_dir)],
        )

    saved: list[Path] = []
    if not args.stdout:
        outputs = {CONFIG_FILE: format_text(report)}
        if tree is not None:
            outputs[STRUCTURE_FILE] = format_tree(tree)
        try:
            output_dir.mkdir(parents=True, exist_ok=True)
            for name, content in outputs.items():
                path = output_dir / name
                path.write_text(content, encoding="utf-8")
                saved.append(path)
        except OSError as exc:
            err.print(f"[bold red]error:[/] cannot save the report: {escape(str(exc))}")
            return 1

    if args.json:
        data = asdict(report) | {"structure": asdict(tree) if tree else None}
        sys.stdout.write(json.dumps(data, indent=2) + "\n")
    else:
        render(Console(), report, tree, saved, show_banner=not args.quiet)
    return 0
