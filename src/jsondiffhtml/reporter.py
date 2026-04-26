"""HTML report generation for JsonDiff results.

All rendering logic lives here. The output is a single self-contained HTML file
(CSS embedded, no CDN calls, no network requests).
"""
from __future__ import annotations

import html
import itertools
from collections.abc import Iterable
from importlib import resources
from pathlib import Path
from typing import Any

from .config import ReportConfig
from .core import JsonDiff, _strip_list_indices
from .models import AddedObj, ChangedObj, RemovedObj

_TEMPLATE_PACKAGE = "jsondiffhtml.templates"


# ---------- JSON value → collapsible HTML tree ----------

_VALUE_TYPE_CSS = {
    "int": "number",
    "float": "number",
    "str": "string",
    "bool": "boolean",
    "NoneType": "string",
}


class _JsonHtmlViewer:
    """Render any JSON-compatible value as a collapsible HTML tree."""

    def __init__(self, json_obj: Any, collapsible: bool = True) -> None:
        self.json_obj = json_obj
        self.collapsible = collapsible

    def render(self) -> str:
        parts = ['<div class="json">']
        if isinstance(self.json_obj, dict):
            for key, value in self.json_obj.items():
                parts.append(self._handle_item(key, value))
        elif isinstance(self.json_obj, list):
            for i, value in enumerate(self.json_obj):
                parts.append(self._handle_item(i, value))
        else:
            parts.append(self._create_primitive("", self.json_obj))
        parts.append("</div>")
        return "".join(parts)

    def _handle_item(self, key: Any, value: Any) -> str:
        if isinstance(value, (dict, list)):
            return self._handle_container(key, value)
        return self._create_primitive(key, value)

    def _handle_container(self, key: Any, value: dict | list) -> str:
        children: list[str] = []
        if isinstance(value, dict):
            for k, v in value.items():
                children.append(self._handle_item(k, v))
        else:
            for i, v in enumerate(value):
                children.append(self._handle_item(i, v))
        checked = " checked" if self.collapsible else ""
        summary_type = "object" if isinstance(value, dict) else "array"
        return (
            '<label class="json__item json__item--collapsible">'
            f'<input type="checkbox" class="json__toggle"{checked}/>'
            f'<span class="json__key">{html.escape(str(key))}</span>'
            f'<span class="json__value json__value--{summary_type}">'
            f'{"{...}" if isinstance(value, dict) else "[...]"}</span>'
            f'{"".join(children)}'
            "</label>"
        )

    def _create_primitive(self, key: Any, value: Any) -> str:
        type_name = type(value).__name__
        css_class = _VALUE_TYPE_CSS.get(type_name, "string")
        if isinstance(value, str):
            rendered = html.escape(f'"{value}"')
        elif value is None:
            rendered = "null"
        elif isinstance(value, bool):
            rendered = "true" if value else "false"
        else:
            rendered = html.escape(str(value))
        key_html = f'<span class="json__key">{html.escape(str(key))}</span>' if str(key) != "" else ""
        return (
            '<div class="json__item">'
            f"{key_html}"
            f'<span class="json__value json__value--{css_class}">{rendered}</span>'
            "</div>"
        )


# ---------- Reporter ----------


def _load_asset(name: str) -> str:
    return resources.files(_TEMPLATE_PACKAGE).joinpath(name).read_text(encoding="utf-8")


def _key_by_path(path: str) -> str:
    """Group key: strip array indices for friendlier section headers."""
    return _strip_list_indices(path)


class HtmlReporter:
    """Render a :class:`JsonDiff` result as an HTML report."""

    def __init__(self, diff: JsonDiff, config: ReportConfig | None = None) -> None:
        self.diff = diff
        self.config = config or ReportConfig()

    # ---- public API ----

    def render(self) -> str:
        """Return the complete HTML document as a string."""
        return self._render_document(
            self.diff.objects_changed,
            self.diff.objects_added,
            self.diff.objects_removed,
        )

    def write(self, output_path: str | Path) -> Path:
        """Write a single-file HTML report. Returns the path written."""
        out = Path(output_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(self.render(), encoding="utf-8")
        return out

    def write_split(self, output_dir: str | Path, filename: str) -> list[Path]:
        """Write the report, splitting into multiple files when large.

        If the total item count is below ``config.split_threshold``, writes a single
        file named ``{filename}.html`` and returns a one-element list. Otherwise
        splits per-category into chunks of ``config.max_items_per_file`` items.
        """
        out_dir = Path(output_dir)
        out_dir.mkdir(parents=True, exist_ok=True)

        total = (
            len(self.diff.objects_changed)
            + len(self.diff.objects_added)
            + len(self.diff.objects_removed)
        )
        if total <= self.config.split_threshold:
            return [self.write(out_dir / f"{filename}.html")]

        paths: list[Path] = []
        for category, items in (
            ("changed", self.diff.objects_changed),
            ("added", self.diff.objects_added),
            ("removed", self.diff.objects_removed),
        ):
            for i, chunk in enumerate(_chunked(items, self.config.max_items_per_file)):
                chunk_changed = chunk if category == "changed" else []
                chunk_added = chunk if category == "added" else []
                chunk_removed = chunk if category == "removed" else []
                doc = self._render_document(chunk_changed, chunk_added, chunk_removed)
                path = out_dir / f"{filename}_{category}_{i}.html"
                path.write_text(doc, encoding="utf-8")
                paths.append(path)
        return paths

    # ---- internal rendering ----

    def _render_document(
        self,
        changed: Iterable[ChangedObj],
        added: Iterable[AddedObj],
        removed: Iterable[RemovedObj],
    ) -> str:
        changed_list = list(changed)
        added_list = list(added)
        removed_list = list(removed)

        if self.config.group_results:
            content = (
                self._render_section("changed", "Changed values", changed_list)
                + self._render_section("added", "Added objects", added_list)
                + self._render_section("removed", "Removed objects", removed_list)
            )
        else:
            content = (
                self._render_flat_section("changed", "Changed values", changed_list)
                + self._render_flat_section("added", "Added objects", added_list)
                + self._render_flat_section("removed", "Removed objects", removed_list)
            )

        tpl = _load_asset("report.html.tpl")
        css = _load_asset("styles.css").replace("%PRIMARY_COLOR%", self.config.primary_color)

        logo_html = ""
        if self.config.logo_url:
            logo_html = f'<img class="logo" src="{html.escape(self.config.logo_url)}" alt="logo">'

        subtitle = (
            f"{len(changed_list)} changed · {len(added_list)} added · {len(removed_list)} removed"
        )

        return (
            tpl.replace("%TITLE%", html.escape(self.config.title))
            .replace("%STYLES%", css)
            .replace("%LOGO%", logo_html)
            .replace("%SUBTITLE%", subtitle)
            .replace("%CHANGED_LEN%", str(len(changed_list)))
            .replace("%ADDED_LEN%", str(len(added_list)))
            .replace("%REMOVED_LEN%", str(len(removed_list)))
            .replace("%CONTENT%", content)
        )

    def _render_section(self, kind: str, heading: str, items: list) -> str:
        if not items:
            body = '<div class="empty-state">No entries.</div>'
        else:
            # Group by path (array indices stripped), preserving first-seen order
            groups: dict[str, list] = {}
            for item in items:
                path = item.dst_path if kind == "added" else item.src_path
                key = _key_by_path(path)
                groups.setdefault(key, []).append(item)

            parts: list[str] = []
            for group_key, group_items in groups.items():
                parts.append('<div class="group">')
                parts.append(
                    f'<h3><code>{html.escape(group_key)}</code> '
                    f"<span>({len(group_items)})</span></h3>"
                )
                for item in group_items:
                    parts.append(self._render_item(kind, item))
                parts.append("</div>")
            body = "".join(parts)

        return (
            f'<details class="section {kind}" id="{kind}" open>'
            f'<summary>{heading} <span class="count-badge">{len(items)}</span></summary>'
            f'<div class="section-body">{body}</div>'
            "</details>"
        )

    def _render_flat_section(self, kind: str, heading: str, items: list) -> str:
        if not items:
            body = '<div class="empty-state">No entries.</div>'
        else:
            body = "".join(self._render_item(kind, item) for item in items)
        return (
            f'<details class="section {kind}" id="{kind}" open>'
            f'<summary>{heading} <span class="count-badge">{len(items)}</span></summary>'
            f'<div class="section-body">{body}</div>'
            "</details>"
        )

    def _render_item(self, kind: str, item: Any) -> str:
        if kind == "changed":
            return self._render_changed(item)
        if kind == "added":
            return self._render_added(item)
        return self._render_removed(item)

    def _render_row(self, label: str, value_html: str) -> str:
        return (
            '<div class="row">'
            f'<div class="label">{html.escape(label)}</div>'
            f'<div class="value">{value_html}</div>'
            "</div>"
        )

    def _render_path(self, path: str, line: int | None) -> str:
        path_html = f'<span class="path">{html.escape(path)}</span>'
        if self.config.show_line_numbers and line and line > 0:
            path_html += f'<span class="ln">(line {line})</span>'
        return path_html

    def _render_readable(self, readable: str | None) -> str:
        if not readable:
            return '<span style="color: var(--muted);">—</span>'
        return f'<span class="readable-name">{html.escape(str(readable))}</span>'

    def _render_annotations(self) -> str:
        if not self.config.include_annotations:
            return ""
        return (
            '<div class="annotations">'
            '<label class="ignore-label">'
            '<input type="checkbox" class="ignore-checkbox"> '
            '<span>Ignore</span>'
            "</label>"
            '<textarea class="comment-box" placeholder="Add a comment..." rows="1"></textarea>'
            "</div>"
        )

    @staticmethod
    def _item_key(kind: str, src_path: str, dst_path: str) -> str:
        # Stable per-item identifier used for persisting annotations in localStorage.
        # Paths contain single quotes which html.escape() converts to &#x27; inside
        # attribute values; the browser unescapes them back when JS reads dataset.
        return f"{kind}::{src_path}::{dst_path}"

    def _render_added(self, item: AddedObj) -> str:
        key = self._item_key("added", item.src_path, item.dst_path)
        return (
            f'<div class="diff-item added" data-item-key="{html.escape(key)}">'
            f"{self._render_row('Label', self._render_readable(item.readable_id_value))}"
            f"{self._render_row('Destination path', self._render_path(item.dst_path, item.dst_path_line_number))}"
            f"{self._render_row('Value', _JsonHtmlViewer(item.value).render())}"
            f"{self._render_annotations()}"
            "</div>"
        )

    def _render_removed(self, item: RemovedObj) -> str:
        key = self._item_key("removed", item.src_path, item.dst_path)
        return (
            f'<div class="diff-item removed" data-item-key="{html.escape(key)}">'
            f"{self._render_row('Label', self._render_readable(item.readable_id_value))}"
            f"{self._render_row('Source path', self._render_path(item.src_path, item.src_path_line_number))}"
            f"{self._render_row('Value', _JsonHtmlViewer(item.value).render())}"
            f"{self._render_annotations()}"
            "</div>"
        )

    def _render_changed(self, item: ChangedObj) -> str:
        key = self._item_key("changed", item.src_path, item.dst_path)
        return (
            f'<div class="diff-item changed" data-item-key="{html.escape(key)}">'
            f"{self._render_row('Label', self._render_readable(item.readable_id_value))}"
            f"{self._render_row('Source path', self._render_path(item.src_path, item.src_path_line_number))}"
            f"{self._render_row('Old value', _JsonHtmlViewer(item.old_value).render())}"
            f"{self._render_row('Destination path', self._render_path(item.dst_path, item.dst_path_line_number))}"
            f"{self._render_row('New value', _JsonHtmlViewer(item.new_value).render())}"
            f"{self._render_annotations()}"
            "</div>"
        )


def _chunked(seq, size):
    it = iter(seq)
    while True:
        chunk = list(itertools.islice(it, size))
        if not chunk:
            break
        yield chunk
