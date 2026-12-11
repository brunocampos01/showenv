import io
import json
import platform
import sys
from importlib import metadata

import pytest

from showenv.cli import main

REPORT_FILES = {"config_env.txt", "structure_project.txt"}


@pytest.fixture
def project(tmp_path, monkeypatch):
    """A small project folder that is also the current directory."""
    monkeypatch.delenv("VIRTUAL_ENV", raising=False)
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "app.py").write_text("print('hi')\n")
    (tmp_path / "README.md").write_text("# demo\n")
    monkeypatch.chdir(tmp_path)
    return tmp_path


def files_in(folder):
    return {p.name for p in folder.iterdir() if p.is_file()}


@pytest.mark.parametrize("flag", ["--version", "-V"])
def test_version_prints_version_and_does_nothing_else(project, capsys, flag):
    assert main([flag]) == 0

    assert capsys.readouterr().out.strip() == f"showenv {metadata.version('showenv')}"
    assert files_in(project) == {"README.md"}


def test_help_prints_usage_and_does_nothing_else(project, capsys):
    assert main(["--help"]) == 0

    assert "usage: showenv" in capsys.readouterr().out
    assert files_in(project) == {"README.md"}


def test_default_run_writes_both_reports_into_the_current_folder(project, capsys):
    assert main(["--quiet"]) == 0

    assert files_in(project) == {"README.md", *REPORT_FILES}
    config = (project / "config_env.txt").read_text(encoding="utf-8")
    assert platform.python_version() in config
    assert "\x1b[" not in config
    structure = (project / "structure_project.txt").read_text(encoding="utf-8")
    assert "└── app.py" in structure
    out = capsys.readouterr().out
    assert platform.python_version() in out
    assert "config_env.txt" in out


def test_reports_do_not_list_themselves_on_the_next_run(project):
    main(["--quiet"])
    main(["--quiet"])

    structure = (project / "structure_project.txt").read_text(encoding="utf-8")
    assert not any(name in structure for name in REPORT_FILES)


def test_path_argument_inspects_another_folder(project, tmp_path_factory):
    elsewhere = tmp_path_factory.mktemp("cwd")

    assert main(["--quiet", str(project)]) == 0

    assert files_in(project) >= REPORT_FILES
    assert files_in(elsewhere) == set()


def test_stdout_flag_writes_no_files(project, capsys):
    assert main(["--quiet", "--stdout"]) == 0

    assert files_in(project) == {"README.md"}
    out = capsys.readouterr().out
    assert platform.python_version() in out
    assert "app.py" in out


def test_output_dir_is_created_and_used(project):
    out_dir = project / "reports" / "env"

    assert main(["--quiet", "--output-dir", str(out_dir)]) == 0

    assert files_in(out_dir) == REPORT_FILES
    assert files_in(project) == {"README.md"}


def test_no_tree_skips_the_structure_report(project, capsys):
    assert main(["--quiet", "--no-tree"]) == 0

    assert files_in(project) == {"README.md", "config_env.txt"}
    assert "app.py" not in capsys.readouterr().out


def test_json_prints_a_machine_readable_report(project, capsys):
    assert main(["--json", "--stdout"]) == 0

    data = json.loads(capsys.readouterr().out)
    assert data["python"]["version"] == platform.python_version()
    assert data["structure"]["children"][1]["name"] == "src"
    assert data["structure"]["children"][1]["children"][0]["name"] == "app.py"


def test_exclude_and_max_depth_shape_the_tree(project):
    (project / "src" / "deep" / "deeper").mkdir(parents=True)
    (project / "notes.log").write_text("x")

    main(["--quiet", "--exclude", "*.log", "--max-depth", "2"])

    structure = (project / "structure_project.txt").read_text(encoding="utf-8")
    assert "notes.log" not in structure
    assert "deep" in structure
    assert "deeper" not in structure


def test_unusable_interpreter_fails_with_a_message(project, capsys):
    assert main(["--quiet", "--python", str(project / "nope")]) == 1

    assert "error" in capsys.readouterr().err.lower()
    assert files_in(project) == {"README.md"}


def test_missing_project_folder_fails(project, capsys):
    assert main([str(project / "missing")]) == 2

    assert "not a folder" in capsys.readouterr().err


def test_names_the_terminal_cannot_encode_do_not_crash(project, monkeypatch):
    (project / "データ.txt").write_text("x")
    raw = io.BytesIO()
    monkeypatch.setattr(sys, "stdout", io.TextIOWrapper(raw, encoding="cp1252"))

    assert main(["--quiet", "--stdout"]) == 0

    sys.stdout.flush()
    assert b"???.txt" in raw.getvalue()


def test_negative_max_depth_is_a_usage_error(project, capsys):
    assert main(["--max-depth", "-1"]) == 2

    assert "must be 0 or more" in capsys.readouterr().err
    assert files_in(project) == {"README.md"}


def test_unwritable_output_dir_fails_with_a_message(project, capsys):
    blocker = project / "taken"
    blocker.write_text("a file, not a folder")

    assert main(["--quiet", "--output-dir", str(blocker / "reports")]) == 1

    assert "cannot save the report" in capsys.readouterr().err


def test_reports_in_a_bracketed_output_dir_are_not_listed(project):
    out_dir = project / "[reports]"
    main(["--quiet", "-o", str(out_dir)])
    main(["--quiet", "-o", str(out_dir)])

    structure = (out_dir / "structure_project.txt").read_text(encoding="utf-8")
    assert not any(name in structure for name in REPORT_FILES)


def test_exclude_accepts_a_trailing_slash(project):
    main(["--quiet", "--exclude", "src/"])

    structure = (project / "structure_project.txt").read_text(encoding="utf-8")
    assert "src" not in structure
