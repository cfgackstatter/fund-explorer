"""Search SEC fund families and chart Yahoo adjusted returns."""

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("fund-explorer")
except PackageNotFoundError:
    __version__ = "0.2.0"
