"""End-to-end example scenarios — also generate browseable HTML reports.

Each test exercises a realistic diff scenario, asserts on the diff result, AND
writes its rendered HTML to ``tests/output/<scenario>.html`` so you can open
the files in a browser to see what the library actually produces.

Run::

    pytest tests/test_examples.py -v

Then open any of the files in ``tests/output/`` in your browser.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from jsondiffhtml import (
    HtmlReporter,
    JsonDiff,
    ListIdentifier,
    ReportConfig,
)

# All HTML reports for human inspection land here.
OUTPUT_DIR = Path(__file__).parent / "output"


@pytest.fixture(scope="session", autouse=True)
def _prepare_output_dir():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    yield
    # Print an index at end of session so the user knows what to open.
    files = sorted(OUTPUT_DIR.rglob("*.html"))
    if files:
        print("\n\nGenerated HTML reports (open in a browser):")
        for f in files:
            print(f"  {f}")


def _write_report(diff: JsonDiff, name: str, config: ReportConfig | None = None) -> Path:
    """Render ``diff`` to ``tests/output/<name>.html`` and return the path."""
    out = OUTPUT_DIR / f"{name}.html"
    HtmlReporter(diff, config).write(out)
    assert out.exists(), f"Expected {out} to be created"
    assert out.stat().st_size > 0, f"{out} is empty"
    html = out.read_text(encoding="utf-8")
    assert html.startswith("<!DOCTYPE html>")
    assert "</html>" in html
    return out


# ---------------------------------------------------------------------------
# 1. Application config drift (the everyday use case)
# ---------------------------------------------------------------------------
def test_scenario_app_config_drift():
    """Primitive value changes in a flat-ish app config.

    Mirrors the most common use case: 'what changed in our config between
    yesterday's deploy and today's'.
    """
    before = {
        "service": "checkout-api",
        "log_level": "INFO",
        "max_connections": 100,
        "feature_flags": {
            "new_payment_flow": False,
            "show_promo_banner": True,
        },
        "database": {"host": "db.internal", "port": 5432, "pool_size": 10},
    }
    after = {
        "service": "checkout-api",
        "log_level": "DEBUG",
        "max_connections": 250,
        "feature_flags": {
            "new_payment_flow": True,
            "show_promo_banner": True,
        },
        "database": {"host": "db.internal", "port": 5432, "pool_size": 25},
    }

    diff = JsonDiff(before, after)

    assert len(diff.objects_changed) == 4  # log_level, max_connections, new_payment_flow, pool_size
    assert len(diff.objects_added) == 0
    assert len(diff.objects_removed) == 0

    changed_paths = {c.src_path for c in diff.objects_changed}
    assert "root['log_level']" in changed_paths
    assert "root['max_connections']" in changed_paths
    assert "root['feature_flags']['new_payment_flow']" in changed_paths
    assert "root['database']['pool_size']" in changed_paths

    _write_report(
        diff,
        "01_app_config_drift",
        ReportConfig(title="Checkout API — config drift between deploys"),
    )


# ---------------------------------------------------------------------------
# 2. User list with ListIdentifier + human-readable label
# ---------------------------------------------------------------------------
def test_scenario_users_list_with_identifier():
    """Match users by ``id`` and label rows with the user's full name."""
    before = {
        "users": [
            {"id": 1, "first_name": "Alice", "last_name": "Anders", "role": "admin"},
            {"id": 2, "first_name": "Bob", "last_name": "Brown", "role": "editor"},
            {"id": 3, "first_name": "Carol", "last_name": "Chen", "role": "viewer"},
            {"id": 4, "first_name": "Dan", "last_name": "Diaz", "role": "viewer"},
        ]
    }
    after = {
        "users": [
            # reordered, Bob promoted, Carol unchanged, Dan removed, Eve added
            {"id": 3, "first_name": "Carol", "last_name": "Chen", "role": "viewer"},
            {"id": 1, "first_name": "Alice", "last_name": "Anders", "role": "admin"},
            {"id": 2, "first_name": "Bob", "last_name": "Brown", "role": "owner"},
            {"id": 5, "first_name": "Eve", "last_name": "Evans", "role": "editor"},
        ]
    }

    diff = JsonDiff(
        before,
        after,
        identifiers_list=[
            ListIdentifier(
                parent_path="root['users']",
                id_key_name="id",
                get_identifier_value_func=lambda u: f"{u['first_name']} {u['last_name']}",
            )
        ],
    )

    # Reordering should NOT count as a change. Only Bob's role change,
    # plus Dan removed and Eve added.
    assert len(diff.objects_changed) == 1
    assert len(diff.objects_added) == 1
    assert len(diff.objects_removed) == 1

    bob_change = diff.objects_changed[0]
    assert bob_change.old_value == "editor"
    assert bob_change.new_value == "owner"
    # Human-readable label propagates from the callback
    assert "Bob Brown" in bob_change.readable_id_value

    _write_report(
        diff,
        "02_users_list_identifier",
        ReportConfig(title="User roster diff (matched by id, labelled by name)"),
    )


# ---------------------------------------------------------------------------
# 3. Nested API response — schema & value changes deep in the tree
# ---------------------------------------------------------------------------
def test_scenario_nested_api_response():
    """Paginated API response with a list of products, matched by sku."""
    before = {
        "page": 1,
        "page_size": 20,
        "total": 142,
        "data": {
            "products": [
                {
                    "sku": "A-001",
                    "title": "Widget",
                    "price": {"amount": 19.99, "currency": "USD"},
                    "stock": {"warehouse_a": 12, "warehouse_b": 8},
                },
                {
                    "sku": "B-002",
                    "title": "Gadget",
                    "price": {"amount": 49.50, "currency": "USD"},
                    "stock": {"warehouse_a": 0, "warehouse_b": 3},
                },
            ]
        },
        "meta": {"generated_at": "2026-04-19T10:00:00Z", "request_id": "abc-123"},
    }
    after = {
        "page": 1,
        "page_size": 20,
        "total": 145,
        "data": {
            "products": [
                # Reordered, Widget changed, Gadget removed, Sprocket added
                {
                    "sku": "C-003",
                    "title": "Sprocket",
                    "price": {"amount": 9.99, "currency": "USD"},
                    "stock": {"warehouse_a": 100},
                },
                {
                    "sku": "A-001",
                    "title": "Widget Pro",
                    "price": {"amount": 24.99, "currency": "USD"},
                    "stock": {"warehouse_a": 5, "warehouse_b": 8, "warehouse_c": 30},
                },
            ]
        },
        "meta": {"generated_at": "2026-04-19T11:00:00Z", "request_id": "def-456"},
    }

    # Match products by SKU so reorder doesn't pollute the diff.
    diff = JsonDiff(
        before,
        after,
        identifiers_list=[
            ListIdentifier(
                parent_path="root['data']['products']",
                id_key_name="sku",
                get_identifier_value_func=lambda p: f"{p['sku']} ({p['title']})",
            )
        ],
    )

    # Per-product nested changes for Widget A-001:
    #   title, price.amount, stock.warehouse_a
    # Plus warehouse_c added inside Widget.
    # Plus Gadget removed entirely, Sprocket added entirely.
    # Plus top-level: total, meta.generated_at, meta.request_id.
    changed_paths = {c.src_path for c in diff.objects_changed}
    assert "root['total']" in changed_paths
    assert "root['meta']['generated_at']" in changed_paths
    assert "root['meta']['request_id']" in changed_paths
    # Widget's title changed; src index is whatever it had in `before` (0).
    assert any(p.endswith("['title']") for p in changed_paths)

    added_values = [a.value for a in diff.objects_added]
    # warehouse_c added inside the existing Widget
    assert any(v == {"warehouse_c": 30} for v in added_values)
    # Sprocket added wholesale
    assert any(isinstance(v, dict) and v.get("sku") == "C-003" for v in added_values)

    removed_values = [r.value for r in diff.objects_removed]
    assert any(isinstance(v, dict) and v.get("sku") == "B-002" for v in removed_values)

    _write_report(
        diff,
        "03_nested_api_response",
        ReportConfig(title="API v1 → v2 response diff (products keyed by SKU)"),
    )


# ---------------------------------------------------------------------------
# 4. Unordered list of primitives — reordering should NOT show as a change
# ---------------------------------------------------------------------------
def test_scenario_unordered_primitive_tags():
    before = {"tags": ["alpha", "beta", "gamma", "delta"]}
    after = {"tags": ["delta", "alpha", "gamma", "beta"]}  # reordered, same set

    diff = JsonDiff(before, after)

    assert diff.objects_changed == []
    assert diff.objects_added == []
    assert diff.objects_removed == []

    _write_report(
        diff,
        "04_unordered_tags_no_diff",
        ReportConfig(title="Unordered tag list — reordering ignored"),
    )


# ---------------------------------------------------------------------------
# 5. Unordered list of objects without an id — canonical fingerprint matching
# ---------------------------------------------------------------------------
def test_scenario_unordered_object_list_no_id():
    """When there's no id key, items are matched by canonical JSON fingerprint."""
    before = {
        "permissions": [
            {"resource": "billing", "action": "read"},
            {"resource": "billing", "action": "write"},
            {"resource": "users", "action": "read"},
        ]
    }
    after = {
        "permissions": [
            # billing:write removed; users:read kept (reordered); reports:read added
            {"resource": "users", "action": "read"},
            {"resource": "billing", "action": "read"},
            {"resource": "reports", "action": "read"},
        ]
    }

    diff = JsonDiff(before, after)

    assert len(diff.objects_added) == 1
    assert diff.objects_added[0].value == {"resource": "reports", "action": "read"}

    assert len(diff.objects_removed) == 1
    assert diff.objects_removed[0].value == {"resource": "billing", "action": "write"}

    assert diff.objects_changed == []

    _write_report(
        diff,
        "05_unordered_objects_no_id",
        ReportConfig(title="Permission set diff (matched by canonical content)"),
    )


# ---------------------------------------------------------------------------
# 6. Themed report — custom color, title, and logo
# ---------------------------------------------------------------------------
def test_scenario_themed_report():
    before = {"k": 1, "removed_only": True}
    after = {"k": 2, "added_only": True}

    diff = JsonDiff(before, after)
    assert len(diff.objects_changed) == 1
    assert len(diff.objects_added) == 1
    assert len(diff.objects_removed) == 1

    out = _write_report(
        diff,
        "06_themed_report",
        ReportConfig(
            title="Release 2.4 — Production Diff",
            primary_color="#16a34a",  # tailwind green-600
            # Inline data-URL logo (so the report stays self-contained / offline-safe)
            logo_url=(
                "data:image/svg+xml;utf8,"
                "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='%2316a34a'>"
                "<path d='M12 2L2 7l10 5 10-5-10-5zm0 7.5L2 14l10 5 10-5-10-4.5z'/></svg>"
            ),
        ),
    )
    html = out.read_text(encoding="utf-8")
    assert "#16a34a" in html
    assert "Release 2.4" in html


# ---------------------------------------------------------------------------
# 7. Filtered diff via included_paths / excluded_paths
# ---------------------------------------------------------------------------
def test_scenario_path_filters():
    before = {
        "public": {"name": "svc", "version": "1.0"},
        "secret": {"api_key": "sk-old", "password": "hunter2"},
        "metrics": {"latency_ms": 100, "qps": 500},
    }
    after = {
        "public": {"name": "svc", "version": "1.1"},
        "secret": {"api_key": "sk-new", "password": "letmein"},
        "metrics": {"latency_ms": 80, "qps": 750},
    }

    # excluded_paths matches each *exact* (index-stripped) leaf path — not a subtree
    # prefix — so list every leaf you want to drop.
    diff = JsonDiff(
        before,
        after,
        excluded_paths=["root['secret']['api_key']", "root['secret']['password']"],
    )

    paths = [c.src_path for c in diff.objects_changed]
    assert "root['public']['version']" in paths
    assert "root['metrics']['latency_ms']" in paths
    assert "root['metrics']['qps']" in paths
    assert not any("secret" in p for p in paths)

    _write_report(
        diff,
        "07_excluded_secrets",
        ReportConfig(title="Public + metrics diff (secrets excluded)"),
    )

    # And the inverse: only include 'metrics'
    only_metrics = JsonDiff(before, after, included_paths=["root['metrics']"])
    metric_paths = [c.src_path for c in only_metrics.objects_changed]
    assert all("metrics" in p for p in metric_paths)
    assert len(metric_paths) == 2

    _write_report(
        only_metrics,
        "07b_included_metrics_only",
        ReportConfig(title="Metrics-only diff"),
    )


# ---------------------------------------------------------------------------
# 8. Flat vs grouped layout — same diff, two presentations
# ---------------------------------------------------------------------------
def test_scenario_flat_vs_grouped():
    before = {
        "section_a": {"x": 1, "y": 2},
        "section_b": {"x": 10, "y": 20},
        "section_c": {"x": 100, "y": 200},
    }
    after = {
        "section_a": {"x": 1, "y": 999},
        "section_b": {"x": 11, "y": 21},
        "section_c": {"x": 100, "y": 999},
    }

    diff = JsonDiff(before, after)
    assert len(diff.objects_changed) == 4

    grouped = _write_report(
        diff, "08a_grouped_layout", ReportConfig(title="Grouped by path", group_results=True)
    )
    flat = _write_report(
        diff, "08b_flat_layout", ReportConfig(title="Flat chronological", group_results=False)
    )
    assert 'class="group"' in grouped.read_text(encoding="utf-8")
    assert 'class="group"' not in flat.read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# 9. Large diff — exercise the auto-split writer
# ---------------------------------------------------------------------------
def test_scenario_large_diff_split():
    before = {f"key_{i:04d}": i for i in range(500)}
    after = {f"key_{i:04d}": i + 1 for i in range(500)}
    # plus a bunch of additions and removals
    for i in range(50):
        before[f"old_{i}"] = i
        after[f"new_{i}"] = i

    diff = JsonDiff(before, after)
    assert len(diff.objects_changed) == 500
    assert len(diff.objects_added) == 50
    assert len(diff.objects_removed) == 50

    cfg = ReportConfig(
        title="Large diff (auto-split demo)",
        split_threshold=200,
        max_items_per_file=150,
    )
    # Use the dedicated subdir so the user can find them easily.
    split_dir = OUTPUT_DIR / "09_large_split"
    split_dir.mkdir(exist_ok=True)
    paths = HtmlReporter(diff, cfg).write_split(split_dir, "report")

    assert len(paths) > 1, "Expected the writer to split into multiple files"
    for p in paths:
        assert p.exists()
        assert p.stat().st_size > 0


# ---------------------------------------------------------------------------
# 10. Edge cases — None values, empty containers, HTML-injection safety
# ---------------------------------------------------------------------------
def test_scenario_edge_cases():
    before = {
        "explicit_null": None,             # present, value is null
        "becomes_null": "had_value",
        "empty_list": [],
        "empty_dict": {},
        "user_input": "<script>alert('xss')</script>",
        "deeply": {"nested": {"value": {"that": {"changes": 1}}}},
    }
    after = {
        "explicit_null": "now_a_string",   # null -> value
        "becomes_null": None,              # value -> null
        "empty_list": [1, 2, 3],
        "empty_dict": {"k": "v"},
        "user_input": "<img src=x onerror=alert(1)>",
        "deeply": {"nested": {"value": {"that": {"changes": 999}}}},
        "new_top_level": {"hello": "world"},
    }

    diff = JsonDiff(before, after)

    paths_changed = {c.src_path for c in diff.objects_changed}
    assert "root['explicit_null']" in paths_changed
    assert "root['becomes_null']" in paths_changed
    assert "root['user_input']" in paths_changed
    assert "root['deeply']['nested']['value']['that']['changes']" in paths_changed

    # For additions, the new key lives in dst_path (src_path is the parent).
    added_dst_paths = [a.dst_path for a in diff.objects_added]
    assert any("empty_list" in p for p in added_dst_paths)
    assert any("empty_dict" in p for p in added_dst_paths)
    assert any("new_top_level" in p for p in added_dst_paths)

    out = _write_report(
        diff,
        "10_edge_cases",
        ReportConfig(title="Edge cases: nulls, empties, injection safety"),
    )
    html = out.read_text(encoding="utf-8")
    # The XSS payload must be escaped, not executable
    assert "<script>alert" not in html
    assert "&lt;script&gt;" in html
    assert "<img src=x onerror=" not in html


# ---------------------------------------------------------------------------
# 11. From real files on disk — the from_files() classmethod with line numbers
# ---------------------------------------------------------------------------
def test_scenario_from_files(tmp_path):
    a = tmp_path / "before.json"
    b = tmp_path / "after.json"
    a.write_text(
        json.dumps({"app": "demo", "version": "1.0.0", "debug": False}, indent=2),
        encoding="utf-8",
    )
    b.write_text(
        json.dumps({"app": "demo", "version": "1.1.0", "debug": True}, indent=2),
        encoding="utf-8",
    )

    diff = JsonDiff.from_files(a, b)
    assert len(diff.objects_changed) == 2

    # Line numbers should be populated when loaded from real files
    assert all(c.src_path_line_number is not None for c in diff.objects_changed)
    assert all(c.dst_path_line_number is not None for c in diff.objects_changed)

    _write_report(
        diff,
        "11_from_files_with_line_numbers",
        ReportConfig(title="Loaded from disk — line numbers populated"),
    )
