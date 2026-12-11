"""Turn a report into plain text (for files) or a styled terminal view."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from pyfiglet import Figlet
from rich import box
from rich.columns import Columns
from rich.console import Console, Group
from rich.panel import Panel
from rich.progress_bar import ProgressBar
from rich.table import Table
from rich.text import Text
from rich.tree import Tree

from showenv import __version__
from showenv.redact import redact
from showenv.report import Report
from showenv.tree import Node

TAGLINE = "Show information about a project: Python, pip, packages, OS and disk usage"
_BANNER_COLORS = ("#00d7ff", "#00afff", "#5f87ff", "#875fff", "#af5fff", "#d75fd7")


def human_size(size: float) -> str:
    for unit in ("B", "KiB", "MiB", "GiB"):
        if size < 1024:
            return f"{size:.0f} {unit}" if unit == "B" else f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} TiB"


def _python_line(report: Report) -> str:
    return f"{report.python.version} ({report.python.implementation})"


def _requirement(name: str, version: str, source: str | None) -> str:
    return f"{name}=={version}" + (f" @ {source}" if source else "")


# ---------------------------------------------------------------- plain text


def _section(title: str, rows: Sequence[tuple[str, str]]) -> list[str]:
    width = max((len(key) for key, _ in rows), default=0)
    return [title, *(f"  {key.ljust(width)}  {value}" for key, value in rows), ""]


def format_text(report: Report) -> str:
    """The environment report saved to ``config_env.txt``."""
    lines = [
        f"showenv {__version__} report",
        f"Generated: {report.generated_at}",
        f"Project:   {report.project}",
        "",
    ]
    lines += _section(
        "System",
        [
            ("OS", report.system.name),
            ("Kernel", f"{report.system.system} {report.system.release}"),
            ("Machine", report.system.machine),
        ],
    )
    lines += _section(
        "Python",
        [
            ("Version", _python_line(report)),
            ("Executable", report.python.executable),
            ("pip", report.python.pip or "not installed"),
        ],
    )
    lines += _section(
        "Disk usage",
        [
            (
                usage.path if usage.label != "total" else "total",
                human_size(usage.bytes)
                + (f"  ({usage.label})" if usage.label == "virtual env" else ""),
            )
            for usage in report.disk_usage
        ],
    )
    lines.append(f"Packages ({len(report.packages)})")
    lines += [f"  {_requirement(p.name, p.version, p.source)}" for p in report.packages]
    return "\n".join(lines).rstrip() + "\n"


# ---------------------------------------------------------------- terminal


def banner() -> Text:
    art = Figlet(font="slant").renderText("showenv").rstrip()
    text = Text()
    lines = art.splitlines()
    for i, line in enumerate(lines):
        color = _BANNER_COLORS[i * len(_BANNER_COLORS) // max(len(lines), 1)]
        text.append(line + "\n", style=f"bold {color}")
    text.append(f"v{__version__}", style="bold")
    text.append(f"  {TAGLINE}", style="dim")
    return text


def _key_values(rows: Sequence[tuple[str, str | Text]]) -> Table:
    grid = Table.grid(padding=(0, 2))
    grid.add_column(style="bold cyan", no_wrap=True)
    grid.add_column(overflow="fold")
    for key, value in rows:
        # Text, not str: rich would read [brackets] in paths as markup
        grid.add_row(key, Text(value) if isinstance(value, str) else value)
    return grid


def _panel(body, title: str) -> Panel:
    return Panel(
        body,
        title=f"[bold]{title}[/]",
        title_align="left",
        border_style="bright_black",
        box=box.ROUNDED,
        padding=(0, 1),
    )


def _system_and_python(report: Report, width: int):
    system = _key_values(
        [
            ("OS", report.system.name),
            ("Kernel", f"{report.system.system} {report.system.release}"),
            ("Machine", report.system.machine),
        ]
    )
    pip = report.python.pip or Text("not installed", style="yellow")
    python = _key_values(
        [
            ("Version", Text(_python_line(report), style="bold green")),
            ("Executable", report.python.executable),
            ("pip", pip),
        ]
    )
    if width < 120:
        return Group(_panel(system, "System"), _panel(python, "Python"))
    row = Table.grid(expand=True, padding=(0, 1))
    row.add_column(ratio=2)
    row.add_column(ratio=3)
    row.add_row(_panel(system, "System"), _panel(python, "Python"))
    return row


def _disk(report: Report) -> Panel:
    total = next(u.bytes for u in report.disk_usage if u.label == "total") or 1
    table = Table(box=None, padding=(0, 2), pad_edge=False, show_header=False)
    table.add_column(no_wrap=True)
    table.add_column(justify="right", style="bold", no_wrap=True)
    table.add_column(no_wrap=True)
    table.add_column(justify="right", style="dim", no_wrap=True)
    for usage in report.disk_usage:
        if usage.label == "total":
            table.add_row(Text("total", style="bold"), human_size(usage.bytes), "", "")
            continue
        name = Text(usage.path + "/", style="bold blue")
        if usage.label == "virtual env":
            name.append("  virtual env", style="dim")
        bar = ProgressBar(total=total, completed=usage.bytes, width=24, complete_style="magenta")
        table.add_row(name, human_size(usage.bytes), bar, f"{usage.bytes / total:.0%}")
    return _panel(table, "Disk usage")


def _packages(report: Report) -> Panel:
    title = f"Packages ({len(report.packages)})"
    if not report.packages:
        return _panel(Text("No packages installed", style="dim"), title)
    items = [Text.assemble((p.name, "bold"), " ", (p.version, "green")) for p in report.packages]
    body: list = [Columns(items, padding=(0, 3), column_first=True)]
    sourced = [p for p in report.packages if p.source]
    if sourced:
        sources = _key_values([(p.name, Text(p.source or "", style="dim")) for p in sourced])
        body += [Text(), Text("Installed from URLs", style="bold"), sources]
    return _panel(Group(*body), title)


def _add_nodes(branch: Tree, children: list[Node]) -> None:
    for child in children:
        if child.is_dir:
            _add_nodes(branch.add(Text(child.name + "/", style="bold blue")), child.children)
        else:
            branch.add(Text(child.name))


def _structure(tree: Node, project: str) -> Panel:
    root = Tree(
        Text(Path(project).name or project, style="bold magenta"), guide_style="bright_black"
    )
    _add_nodes(root, tree.children)
    dirs, files = tree.count()
    summary = Text(
        f"{dirs} {'directory' if dirs == 1 else 'directories'}, "
        f"{files} {'file' if files == 1 else 'files'}",
        style="dim",
    )
    return _panel(Group(root, Text(), summary), "Project structure")


def render(
    console: Console,
    report: Report,
    tree: Node | None,
    saved: Sequence[Path],
    show_banner: bool = True,
) -> None:
    """Print the report as panels, tables and a coloured tree."""
    if show_banner:
        console.print(banner())
        console.print()
    console.print(Text.assemble(("Project ", "dim"), (report.project, "bold")))
    console.print(_system_and_python(report, console.width))
    console.print(_disk(report))
    console.print(_packages(report))
    if tree is not None:
        console.print(_structure(tree, report.project))
    if saved:
        line = Text("Saved ", style="bold green")
        for i, path in enumerate(saved):
            line.append((", " if i else "") + path.name, style="bold")
        folder = redact(str(saved[0].parent), str(Path.home().resolve()))
        line.append(f" in {folder}", style="dim")
        console.print(line)
    else:
        console.print(Text("Nothing saved (--stdout)", style="dim"))
