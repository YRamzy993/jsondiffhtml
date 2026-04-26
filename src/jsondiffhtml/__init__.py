"""jsondiffhtml — deep-diff two JSON files and emit a modern HTML report.

Quick start::

    from jsondiffhtml import JsonDiff, HtmlReporter, ReportConfig

    diff = JsonDiff.from_files("before.json", "after.json")
    HtmlReporter(diff, ReportConfig(title="My Diff")).write("report.html")
"""
from __future__ import annotations

__version__ = "0.1.0"

from .config import ReportConfig
from .core import JsonDiff, ListIdentifier
from .line_mapper import JsonPathLineNumberMapper
from .models import AddedObj, ChangedObj, RemovedObj
from .reporter import HtmlReporter

__all__ = [
    "__version__",
    "JsonDiff",
    "ListIdentifier",
    "ReportConfig",
    "HtmlReporter",
    "AddedObj",
    "ChangedObj",
    "RemovedObj",
    "JsonPathLineNumberMapper",
]
