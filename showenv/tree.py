"""Folder structure of a project, rendered like the ``tree`` command."""

from __future__ import annotations

import os
from collections.abc import Iterable
from dataclasses import dataclass, field
from fnmatch import fnmatch
from pathlib import Path

DEFAULT_EXCLUDE: tuple[str, ...] = (
    ".git",
    ".hg",
    ".svn",
    "__pycache__",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    ".tox",
    ".nox",
    ".ipynb_checkpoints",
    "node_modules",
    "*.egg-info",
    ".DS_Store",
)


@dataclass
class Node:
    name: str
    is_dir: bool
    children: list[Node] = field(default_factory=list)

    def count(self) -> tuple[int, int]:
        """(directories, files) below this node, not counting the node itself."""
        dirs = files = 0
        for child in self.children:
            if child.is_dir:
                sub_dirs, sub_files = child.count()
                dirs += 1 + sub_dirs
                files += sub_files
            else:
                files += 1
        return dirs, files


def is_virtualenv(path: Path) -> bool:
    # os.path.isfile, not Path.is_file: before Python 3.14 the latter raises
    # PermissionError for a folder the user can't read.
    return os.path.isfile(os.path.join(path, "pyvenv.cfg"))


def _excluded(entry: os.DirEntry[str], rel: str, patterns: Iterable[str]) -> bool:
    for pattern in patterns:
        if pattern.startswith("/"):
            if fnmatch(rel, pattern[1:]):
                return True
        elif fnmatch(entry.name, pattern):
            return True
    return False


def scan_tree(
    root: Path,
    max_depth: int | None = None,
    exclude: Iterable[str] = (),
) -> Node:
    """Walk ``root`` without following symlinks.

    Skips :data:`DEFAULT_EXCLUDE`, virtual environments and the extra ``exclude``
    patterns. A pattern matches entry names at any depth; one starting with ``/``
    matches the path relative to ``root`` instead.
    """
    # "data/" means the folder "data": names never end with a slash
    patterns = (*DEFAULT_EXCLUDE, *(p.rstrip("/") or p for p in exclude))

    def walk(path: Path, rel: str, depth: int) -> list[Node]:
        try:
            entries = list(os.scandir(path))
        except OSError:
            return []
        nodes = []
        for entry in sorted(entries, key=lambda e: (e.name.lower(), e.name)):
            entry_rel = f"{rel}/{entry.name}" if rel else entry.name
            if _excluded(entry, entry_rel, patterns):
                continue
            is_dir = entry.is_dir(follow_symlinks=False)
            if is_dir and is_virtualenv(Path(entry.path)):
                continue
            node = Node(entry.name, is_dir)
            if is_dir and (max_depth is None or depth < max_depth):
                node.children = walk(Path(entry.path), entry_rel, depth + 1)
            nodes.append(node)
        return nodes

    return Node(".", True, walk(Path(root), "", 1))


def format_tree(node: Node) -> str:
    lines = [node.name]

    def add(children: list[Node], prefix: str) -> None:
        for i, child in enumerate(children):
            last = i == len(children) - 1
            lines.append(f"{prefix}{'└── ' if last else '├── '}{child.name}")
            add(child.children, prefix + ("    " if last else "│   "))

    add(node.children, "")
    dirs, files = node.count()
    summary = (
        f"{dirs} {'directory' if dirs == 1 else 'directories'}, "
        f"{files} {'file' if files == 1 else 'files'}"
    )
    return "\n".join(lines) + f"\n\n{summary}\n"


def build_tree(
    root: Path,
    max_depth: int | None = None,
    exclude: Iterable[str] = (),
) -> str:
    return format_tree(scan_tree(root, max_depth, exclude))
