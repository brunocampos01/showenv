"""Report of a project's environment: OS, Python, pip, packages, disk usage and structure."""

from importlib import metadata

try:
    __version__ = metadata.version("showenv")
except metadata.PackageNotFoundError:  # running from a source checkout that isn't installed
    __version__ = "0+unknown"
