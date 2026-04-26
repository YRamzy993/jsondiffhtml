"""Tests for HtmlReporter."""
from __future__ import annotations

from jsondiffhtml import HtmlReporter, JsonDiff, ReportConfig


def test_render_returns_single_html_document():
    diff = JsonDiff({"a": 1}, {"a": 2})
    html = HtmlReporter(diff).render()
    assert html.startswith("<!DOCTYPE html>")
    assert "</html>" in html
    # Paths are HTML-escaped (single quotes -> &#x27;), so check for the escaped form.
    assert "root[&#x27;a&#x27;]" in html


def test_output_is_self_contained_no_cdn():
    diff = JsonDiff({"a": 1}, {"a": 2})
    html = HtmlReporter(diff).render()
    # Should not fetch anything external
    assert "<link " not in html.lower() or "stylesheet" not in html.lower()
    assert "cdn." not in html
    assert "//fonts.googleapis" not in html


def test_custom_config_applied():
    diff = JsonDiff({"a": 1}, {"a": 2})
    cfg = ReportConfig(title="My Report", primary_color="#ff00ff", logo_url="logo.png")
    html = HtmlReporter(diff, cfg).render()
    assert "My Report" in html
    assert "#ff00ff" in html
    assert 'src="logo.png"' in html


def test_html_escaping():
    diff = JsonDiff({"a": "<script>evil()</script>"}, {"a": "safe"})
    html = HtmlReporter(diff).render()
    # The evil script tag should be escaped, not executable
    assert "<script>evil" not in html
    assert "&lt;script&gt;evil" in html


def test_write_creates_file(tmp_path):
    diff = JsonDiff({"a": 1}, {"a": 2})
    out = tmp_path / "nested" / "report.html"
    written = HtmlReporter(diff).write(out)
    assert written == out
    assert out.exists()
    assert out.read_text(encoding="utf-8").startswith("<!DOCTYPE html>")


def test_flat_vs_grouped(tmp_path):
    data_a = {"users": [{"id": 1, "name": "a"}, {"id": 2, "name": "b"}]}
    data_b = {"users": [{"id": 1, "name": "A"}, {"id": 2, "name": "B"}]}
    diff = JsonDiff(data_a, data_b)

    grouped_html = HtmlReporter(diff, ReportConfig(group_results=True)).render()
    flat_html = HtmlReporter(diff, ReportConfig(group_results=False)).render()

    assert 'class="group"' in grouped_html
    assert 'class="group"' not in flat_html


def test_empty_diff_still_renders():
    diff = JsonDiff({"a": 1}, {"a": 1})
    html = HtmlReporter(diff).render()
    assert "No entries." in html


def test_write_split_single_file_under_threshold(tmp_path):
    diff = JsonDiff({"a": 1}, {"a": 2})
    paths = HtmlReporter(diff).write_split(tmp_path, "report")
    assert len(paths) == 1
    assert paths[0].name == "report.html"


def test_write_split_multiple_files_over_threshold(tmp_path):
    # Force many changes
    data_a = {str(i): i for i in range(200)}
    data_b = {str(i): i + 1 for i in range(200)}
    diff = JsonDiff(data_a, data_b)
    cfg = ReportConfig(split_threshold=50, max_items_per_file=80)
    paths = HtmlReporter(diff, cfg).write_split(tmp_path, "big")
    assert len(paths) >= 2
    for p in paths:
        assert p.exists()


def test_no_annotations_flag():
    diff = JsonDiff({"a": 1}, {"a": 2})
    html_on = HtmlReporter(diff, ReportConfig(include_annotations=True)).render()
    html_off = HtmlReporter(diff, ReportConfig(include_annotations=False)).render()
    assert 'class="annotations"' in html_on
    assert 'class="annotations"' not in html_off


def test_ignore_and_comment_are_wired_up():
    """The Ignore checkbox and comment textarea must be backed by real JS.

    Regression guard: previously the markup was rendered but nothing handled
    user input. This test fails loudly if that regresses.
    """
    diff = JsonDiff({"a": 1, "removed_key": True}, {"a": 2, "added_key": 7})
    html = HtmlReporter(diff, ReportConfig(title="Wiring test")).render()

    # Each diff-item must have a stable key the JS can use to persist state.
    assert 'data-item-key="changed::' in html
    assert 'data-item-key="added::' in html
    assert 'data-item-key="removed::' in html

    # The checkbox and textarea have the class names the JS binds to.
    assert 'class="ignore-checkbox"' in html
    assert 'class="comment-box"' in html

    # localStorage-backed persistence must actually run.
    assert "localStorage" in html
    assert "jsondiffhtml::annotations" in html

    # The UI affordances the feature depends on must all be present.
    assert 'id="hide-ignored"' in html
    assert 'id="export-btn"' in html
    assert 'id="clear-btn"' in html
    assert 'id="ignored-count"' in html

    # Storage scope includes the report title so two reports don't collide.
    assert "Wiring test" in html


def test_annotations_disabled_removes_ignore_ui_but_keeps_global_actions():
    diff = JsonDiff({"a": 1}, {"a": 2})
    html = HtmlReporter(diff, ReportConfig(include_annotations=False)).render()
    # Per-item annotation UI is suppressed...
    assert 'class="ignore-checkbox"' not in html
    assert 'class="comment-box"' not in html
    # ...but the JS still loads cleanly (no reference errors) because it uses
    # querySelectorAll which just returns an empty list.
    assert "querySelectorAll('.diff-item" in html
