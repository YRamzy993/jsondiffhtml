"""`json-diff` command-line interface."""
from __future__ import annotations

import argparse
import sys

from . import __version__
from .config import ReportConfig
from .core import JsonDiff
from .reporter import HtmlReporter


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="json-diff",
        description="Diff two JSON files and produce a modern HTML report.",
    )
    parser.add_argument("file_a", help="Source JSON file (the 'before')")
    parser.add_argument("file_b", help="Destination JSON file (the 'after')")
    parser.add_argument(
        "-o", "--output", default="diff_report.html",
        help="Output HTML file path (default: %(default)s)",
    )
    parser.add_argument("--title", default="JSON Diff Report", help="Report title")
    parser.add_argument(
        "--primary-color", default="#2563eb",
        help="Primary theme color, any valid CSS color (default: %(default)s)",
    )
    parser.add_argument("--logo-url", default=None, help="Optional logo image URL")
    parser.add_argument(
        "--flat", action="store_true",
        help="Use flat chronological view instead of grouping by path",
    )
    parser.add_argument(
        "--no-annotations", action="store_true",
        help="Do not render per-item ignore checkbox and comment box",
    )
    parser.add_argument(
        "--no-line-numbers", action="store_true",
        help="Do not include source-file line numbers",
    )
    parser.add_argument(
        "--include-path", action="append", default=[], metavar="PATH",
        help="Only include diffs whose path contains this substring; repeatable",
    )
    parser.add_argument(
        "--exclude-path", action="append", default=[], metavar="PATH",
        help="Exclude diffs whose (index-stripped) path matches exactly; repeatable",
    )
    parser.add_argument(
        "--version", action="version", version=f"jsondiffhtml {__version__}",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)

    diff = JsonDiff.from_files(
        args.file_a,
        args.file_b,
        included_paths=args.include_path or None,
        excluded_paths=args.exclude_path or None,
    )

    config = ReportConfig(
        title=args.title,
        primary_color=args.primary_color,
        logo_url=args.logo_url,
        group_results=not args.flat,
        show_line_numbers=not args.no_line_numbers,
        include_annotations=not args.no_annotations,
    )

    out_path = HtmlReporter(diff, config).write(args.output)
    print(
        f"Wrote {out_path}  "
        f"(changed: {len(diff.objects_changed)}, "
        f"added: {len(diff.objects_added)}, "
        f"removed: {len(diff.objects_removed)})"
    )
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
