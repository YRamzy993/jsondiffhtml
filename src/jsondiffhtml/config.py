"""Report configuration dataclass."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class ReportConfig:
    """Controls the look, feel, and layout of the HTML diff report.

    Attributes:
        title: Page title and main heading.
        logo_url: Optional URL or local path shown in the header.
        primary_color: Theme color (any valid CSS color) wired into CSS variables.
        group_results: If True, group items by JSON path; otherwise flat chronological.
        show_line_numbers: Include source-file line numbers alongside paths.
        include_annotations: Render per-item ignore checkbox and comment textarea.
        split_threshold: If total diff items exceed this, write multiple output files.
        max_items_per_file: Target number of items per split file when splitting.
    """

    title: str = "JSON Diff Report"
    logo_url: str | None = None
    primary_color: str = "#2563eb"
    group_results: bool = True
    show_line_numbers: bool = True
    include_annotations: bool = True
    split_threshold: int = 50_000
    max_items_per_file: int = 30_000
