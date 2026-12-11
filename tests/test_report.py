import json
import platform
import sys
import venv
from importlib import metadata
from pathlib import Path

import pytest

from showenv.report import ProbeError, collect_report


@pytest.fixture(scope="module")
def fake_venv(tmp_path_factory) -> Path:
    """A real, pip-less virtualenv holding one fake package installed from a private URL."""
    env = tmp_path_factory.mktemp("env") / ".venv"
    venv.create(env, with_pip=False)
    site = (
        next(env.glob("Lib/site-packages"))
        if sys.platform == "win32"
        else next(env.glob("lib/python*/site-packages"))
    )
    dist = site / "secretpkg-1.2.3.dist-info"
    dist.mkdir()
    (dist / "METADATA").write_text("Metadata-Version: 2.1\nName: secretpkg\nVersion: 1.2.3\n")
    (dist / "direct_url.json").write_text(
        json.dumps({"url": "https://ghp_token123@github.com/org/secretpkg.git"})
    )
    return env


@pytest.fixture(autouse=True)
def no_active_venv(monkeypatch):
    monkeypatch.delenv("VIRTUAL_ENV", raising=False)


def sizes(report) -> dict[str, int]:
    return {usage.path: usage.bytes for usage in report.disk_usage}


def test_reports_the_given_interpreter_and_its_packages(tmp_path):
    report = collect_report(tmp_path, python=sys.executable)

    assert report.python.version == platform.python_version()
    assert report.python.implementation == platform.python_implementation()
    versions = {pkg.name.lower(): pkg.version for pkg in report.packages}
    assert versions["pytest"] == metadata.version("pytest")


def test_measures_data_virtualenvs_and_total(tmp_path):
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "train.csv").write_bytes(b"a" * 1234)
    (tmp_path / "src" / "env").mkdir(parents=True)
    (tmp_path / "src" / "env" / "pyvenv.cfg").write_bytes(b"b" * 100)
    (tmp_path / "README.md").write_bytes(b"c" * 10)

    report = collect_report(tmp_path, python=sys.executable)

    assert sizes(report) == {"data": 1234, "src/env": 100, ".": 1344}


def test_finds_the_project_virtualenv_when_none_is_active(fake_venv):
    project = fake_venv.parent

    report = collect_report(project)

    assert ".venv" in report.python.executable
    assert report.python.pip is None
    assert [(p.name, p.version) for p in report.packages] == [("secretpkg", "1.2.3")]


def test_active_virtualenv_wins_over_the_current_interpreter(fake_venv, tmp_path, monkeypatch):
    monkeypatch.setenv("VIRTUAL_ENV", str(fake_venv))

    report = collect_report(tmp_path)

    assert [p.name for p in report.packages] == ["secretpkg"]


def test_credentials_in_package_sources_are_masked(fake_venv):
    report = collect_report(fake_venv.parent)

    assert report.packages[0].source == "https://****@github.com/org/secretpkg.git"


def test_home_directory_is_abbreviated(tmp_path, monkeypatch):
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path))

    report = collect_report(tmp_path, python=sys.executable)

    assert report.project == "~"


def test_unusable_interpreter_raises_probe_error(tmp_path):
    with pytest.raises(ProbeError):
        collect_report(tmp_path, python=str(tmp_path / "no-such-python"))


@pytest.fixture(autouse=True)
def no_active_conda(monkeypatch):
    monkeypatch.delenv("CONDA_PREFIX", raising=False)


def test_project_virtualenv_wins_over_an_active_one_elsewhere(fake_venv, tmp_path, monkeypatch):
    other = tmp_path / "other-env"
    venv.create(other, with_pip=False)
    monkeypatch.setenv("VIRTUAL_ENV", str(other))

    report = collect_report(fake_venv.parent)

    assert [p.name for p in report.packages] == ["secretpkg"]


def test_active_conda_environment_is_used(fake_venv, tmp_path, monkeypatch):
    monkeypatch.setenv("CONDA_PREFIX", str(fake_venv))

    report = collect_report(tmp_path)

    assert [p.name for p in report.packages] == ["secretpkg"]


def test_a_broken_package_does_not_hide_the_others(tmp_path):
    env = tmp_path / ".venv"
    venv.create(env, with_pip=False)
    site = next(
        env.glob("Lib/site-packages" if sys.platform == "win32" else "lib/python*/site-packages")
    )
    for name, meta in [("good-1.0", "Name: good\nVersion: 1.0\n"), ("broken-0", "Name: broken\n")]:
        (site / f"{name}.dist-info").mkdir()
        (site / f"{name}.dist-info" / "METADATA").write_text(f"Metadata-Version: 2.1\n{meta}")

    report = collect_report(tmp_path)

    assert {(p.name, p.version) for p in report.packages} == {("good", "1.0"), ("broken", "?")}
