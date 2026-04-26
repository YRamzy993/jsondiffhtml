# Changelog

All notable changes to this project are documented here. The format is based on
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project
adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] — Initial release

### Added
- Native deep-diff engine for JSON values: dicts, lists (ordered, identifier-keyed,
  or unordered via canonical fingerprinting), and primitives.
- `JsonDiff` class and `JsonDiff.from_files()` classmethod.
- `ListIdentifier` for identifier-based matching of unordered object lists, with
  optional human-readable label callbacks.
- Include / exclude path filters (`included_paths`, `excluded_paths`).
- Source-file line-number tracking via `JsonPathLineNumberMapper` — every diff
  carries the line it appears on in the pretty-printed JSON.
- `HtmlReporter` producing a single self-contained HTML file: inline CSS, inline
  vanilla-JS filter bar and search, collapsible JSON-tree viewer, grouped-by-path
  or flat view, per-item ignore checkbox and comment textarea, responsive layout.
- `ReportConfig` dataclass: `title`, `logo_url`, `primary_color`,
  `group_results`, `show_line_numbers`, `include_annotations`,
  `split_threshold`, `max_items_per_file`.
- `json-diff` CLI entry point.
- `py.typed` marker for type-hint consumers.
- Zero runtime dependencies; Python 3.9+.

### Notes
- This release supersedes an earlier internal two-file module. The diff engine has
  been rewritten from scratch: `deepdiff` has been removed, several bugs fixed
  (`isinstance` typo on comparison branches, `None`-value detected as missing key,
  unmatched paren in removed-item rendering), `print()` debug output replaced with
  proper logging, and HTML rendering decoupled from result models.
