from pathlib import Path
from textwrap import dedent

from showenv.tree import build_tree


def make(root: Path, *paths: str) -> None:
    """Create files (and their folders); a path ending in "/" is an empty folder."""
    for rel in paths:
        target = root / rel
        if rel.endswith("/"):
            target.mkdir(parents=True, exist_ok=True)
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text("x")


def test_renders_nested_project_sorted_case_insensitively(tmp_path):
    make(tmp_path, "README.md", "data/raw/train.csv", "data/raw/test.csv", "LICENSE", "src/app.py")

    assert build_tree(tmp_path) == dedent("""\
        .
        ├── data
        │   └── raw
        │       ├── test.csv
        │       └── train.csv
        ├── LICENSE
        ├── README.md
        └── src
            └── app.py

        3 directories, 5 files
        """)


def test_max_depth_stops_descending(tmp_path):
    make(tmp_path, "a/b/c/deep.txt", "top.txt")

    assert build_tree(tmp_path, max_depth=2) == dedent("""\
        .
        ├── a
        │   └── b
        └── top.txt

        2 directories, 1 file
        """)


def test_skips_vcs_caches_and_virtualenvs_by_default(tmp_path):
    make(
        tmp_path,
        ".git/HEAD",
        "pkg/__pycache__/mod.cpython-312.pyc",
        "pkg/mod.py",
        "node_modules/left-pad/index.js",
        "showenv.egg-info/PKG-INFO",
        "my-env/pyvenv.cfg",
        "my-env/lib/site.py",
        ".github/workflows/ci.yml",
    )

    assert build_tree(tmp_path) == dedent("""\
        .
        ├── .github
        │   └── workflows
        │       └── ci.yml
        └── pkg
            └── mod.py

        3 directories, 2 files
        """)


def test_extra_patterns_match_names_anywhere_or_root_paths_with_leading_slash(tmp_path):
    make(tmp_path, "notes.log", "sub/notes.log", "report.txt", "sub/report.txt")

    tree = build_tree(tmp_path, exclude=["*.log", "/report.txt"])

    assert tree == dedent("""\
        .
        └── sub
            └── report.txt

        1 directory, 1 file
        """)


def test_empty_folder(tmp_path):
    assert build_tree(tmp_path) == ".\n\n0 directories, 0 files\n"
