"""Collect facts about a project's environment."""

from __future__ import annotations

import contextlib
import json
import os
import platform
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from showenv.redact import redact
from showenv.tree import is_virtualenv

# Runs inside the interpreter being inspected, which may be older than showenv's
# own: keep it to syntax and modules available since Python 3.6.
_PROBE = r"""
import json, platform, sys
try:
    from importlib import metadata
except ImportError:
    metadata = None
packages, seen = [], set()
if metadata is not None:
    for dist in metadata.distributions():
        try:  # a broken install must not hide every other package
            name = dist.metadata.get("Name")
            version = dist.version or "?"
        except Exception:
            continue
        if not name or name.lower() in seen:
            continue
        seen.add(name.lower())
        url = None
        try:
            url = json.loads(dist.read_text("direct_url.json") or "{}").get("url")
        except Exception:
            pass
        packages.append({"name": name, "version": version, "url": url})
try:
    import pip
    pip_version = pip.__version__
except Exception:
    pip_version = None
print(json.dumps({
    "version": platform.python_version(),
    "implementation": platform.python_implementation(),
    "executable": sys.executable,
    "pip": pip_version,
    "packages": packages,
}))
"""
_PROBE_TIMEOUT = 60


class ProbeError(RuntimeError):
    """The Python interpreter to inspect could not be run."""


@dataclass(frozen=True)
class SystemInfo:
    name: str
    system: str
    release: str
    machine: str


@dataclass(frozen=True)
class PythonInfo:
    version: str
    implementation: str
    executable: str
    pip: str | None


@dataclass(frozen=True)
class Package:
    name: str
    version: str
    source: str | None = None


@dataclass(frozen=True)
class DiskUsage:
    label: str
    path: str
    bytes: int


@dataclass(frozen=True)
class Report:
    project: str
    generated_at: str
    system: SystemInfo
    python: PythonInfo
    packages: list[Package]
    disk_usage: list[DiskUsage]


def _env_python(env: Path) -> Path | None:
    """The interpreter of a virtualenv or conda environment, if there is one."""
    if os.name == "nt":
        options = [env / "Scripts" / "python.exe", env / "python.exe"]
    else:
        options = [env / "bin" / "python"]
    return next((p for p in options if os.path.isfile(p)), None)


def _is_inside(path: Path, root: Path) -> bool:
    try:
        path.resolve().relative_to(root)
    except (OSError, ValueError):
        return False
    return True


def find_python(root: Path) -> str:
    """The interpreter whose packages describe the project.

    In order: the active virtualenv if it is inside the project, a virtualenv
    inside the project folder, the active virtualenv or conda environment, and
    finally the interpreter running showenv.
    """
    active = [
        Path(os.environ[var]) for var in ("VIRTUAL_ENV", "CONDA_PREFIX") if os.environ.get(var)
    ]
    candidates = [env for env in active if _is_inside(env, root)]
    with contextlib.suppress(OSError):
        candidates += sorted(p for p in root.iterdir() if p.is_dir() and is_virtualenv(p))
    candidates += active
    for env in candidates:
        python = _env_python(env)
        if python is not None:
            return str(python)
    return sys.executable


def _probe(python: str) -> dict:
    # Run from an empty folder so files in the project (a json.py, say) can't
    # shadow the standard library modules the probe imports.
    with tempfile.TemporaryDirectory() as empty:
        try:
            result = subprocess.run(
                [python, "-c", _PROBE],
                capture_output=True,
                # the probe's JSON is ASCII, but its error output may not be
                encoding="utf-8",
                errors="replace",
                env={**os.environ, "PYTHONIOENCODING": "utf-8"},
                cwd=empty,
                timeout=_PROBE_TIMEOUT,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise ProbeError(f"cannot run {python}: {exc}") from exc
    if result.returncode != 0:
        detail = result.stderr.strip().splitlines()[-1:] or ["no error output"]
        raise ProbeError(f"{python} exited with code {result.returncode}: {detail[0]}")
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise ProbeError(f"unexpected output from {python}") from exc


def _system_info() -> SystemInfo:
    system = platform.system()
    name = None
    if system == "Linux":
        with contextlib.suppress(OSError):
            name = platform.freedesktop_os_release().get("PRETTY_NAME")
    elif system == "Darwin":
        name = f"macOS {platform.mac_ver()[0]}"
    elif system == "Windows":
        name = f"Windows {platform.release()}"
    return SystemInfo(
        name=name or platform.platform(),
        system=system,
        # the kernel version; on Windows release() is the marketing name ("11")
        release=platform.version() if system == "Windows" else platform.release(),
        machine=platform.machine(),
    )


def _disk_usage(root: Path) -> list[DiskUsage]:
    """Bytes used by ``data/``, by each virtualenv, and by the whole project."""
    tracked: dict[str, str] = {}  # relative path -> label
    if (root / "data").is_dir():
        tracked["data"] = "data"
    totals: dict[str, int] = {}
    total = 0
    for dirpath, _dirnames, filenames in os.walk(root):
        rel = Path(dirpath).relative_to(root).as_posix()
        if "pyvenv.cfg" in filenames and rel != ".":
            tracked[rel] = "virtual env"
        size = 0
        for name in filenames:
            with contextlib.suppress(OSError):
                size += os.lstat(os.path.join(dirpath, name)).st_size
        total += size
        for path in tracked:
            if rel == path or rel.startswith(path + "/"):
                totals[path] = totals.get(path, 0) + size
    usage = [DiskUsage(label, path, totals.get(path, 0)) for path, label in tracked.items()]
    usage.sort(key=lambda u: (u.label != "data", u.path))
    usage.append(DiskUsage("total", ".", total))
    return usage


def collect_report(root: Path, python: str | None = None) -> Report:
    """Describe the project at ``root`` and the Python environment it uses.

    ``python`` is the interpreter to inspect; by default it is found with
    :func:`find_python`. Secrets in URLs are masked and the home folder is
    shown as ``~``.
    """
    root = Path(root).resolve()
    info = _probe(python or find_python(root))
    home = str(Path.home().resolve())
    return Report(
        project=redact(str(root), home),
        generated_at=datetime.now().astimezone().isoformat(timespec="seconds"),
        system=_system_info(),
        python=PythonInfo(
            version=info["version"],
            implementation=info["implementation"],
            executable=redact(info["executable"], home),
            pip=info["pip"],
        ),
        packages=sorted(
            (
                Package(p["name"], p["version"], redact(p["url"], home) if p["url"] else None)
                for p in info["packages"]
            ),
            key=lambda p: p.name.lower(),
        ),
        disk_usage=_disk_usage(root),
    )
