# Changelog

## 3.1.0 — 2026-12-11

### Changed
- `showenv PATH` reports the virtualenv inside `PATH` even when another virtualenv is active; the active one is used only when the project has none.
- An active conda environment (`$CONDA_PREFIX`) is reported when there is no virtualenv.

### Fixed
- With a home folder of `/` (common in containers), every `/` in the report was turned into `~`.
- One broken package (missing name or version) no longer stops the whole package list; its version is shown as `?`.
- Error output of the inspected interpreter that isn't valid in the console encoding no longer crashes showenv.
- A folder showenv can't read no longer crashes it, or hides the project's virtualenv, on Python 3.10–3.13.
- `--max-depth` rejects negative numbers instead of silently showing one level.
- A report folder that can't be created or written gives a clear error instead of a traceback.
- `--exclude data/` (with a trailing slash) now works like `--exclude data`.
- Report files saved in a folder with `[brackets]` in its name are no longer listed in the structure.

### CI
- Tests also run on Python 3.11 and 3.13; workflows use read-only permissions.
- The release workflow runs lint and tests before it publishes to PyPI.

## 3.0.3 — 2026-12-11

### Fixed
- README footer on PyPI: removed the extra blue envelope PyPI adds to email links and the underlines between icons.

## 3.0.2 — 2026-12-11

### Fixed
- README on PyPI: the text sample of the terminal view was misaligned because PyPI's font draws box characters at a different width. The sample now uses ASCII boxes, which line up in any font.

## 3.0.1 — 2026-12-11

### Fixed
- README on PyPI: the screenshot and the footer icons were broken (relative links), and links to the changelog and release workflow now point to GitHub.
- README shows a text sample of the terminal view, so the output is visible even where images aren't.

## 3.0.0 — 2026-12-11

A rewrite in pure Python. showenv no longer runs shell scripts or system tools.

### Breaking
- Requires Python 3.10 or newer.
- The folder structure shows 3 levels by default; use `-L 0` for the full tree.
- `showenv.showenv.install_prereq` was removed; use the `showenv` command or `showenv.cli.main`.

### Added
- Rich terminal view: colored banner, System and Python panels, disk-usage bars, package grid and colored tree.
- Options: `PATH`, `--output-dir`, `--stdout`, `--json`, `--python`, `--max-depth`, `--exclude`, `--no-tree`, `--quiet`, `--version`.
- Reports the project's own environment: the active virtualenv, or a virtualenv inside the project, before the interpreter running showenv.
- Shows the URL a package was installed from, with credentials masked; the home folder is shown as `~`.
- Disk usage of every virtualenv in the project, not only `venv*/`.
- Works on Linux, macOS and Windows.
- Tests and CI on all three systems.

### Fixed
- No longer runs `sudo apt install tree` on every run.
- `--help` no longer runs the whole tool.
- Reports are written to the output folder directly instead of into the installed package, which failed for system-wide installs.
- The structure report no longer lists the report files themselves.
- Installing showenv no longer pins unrelated packages (`virtualenv`, `click`, `wheel`, ...) or copies `.sh`/`.txt` files into `bin/`.
- Paths with spaces or `[brackets]`, and file names the terminal can't encode, no longer break the output.

## 2.0 and earlier
Shell-script based versions; see the git history.
