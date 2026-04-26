"""Tests for the native diff engine."""
from __future__ import annotations

from pathlib import Path

from jsondiffhtml import JsonDiff, ListIdentifier

FIXTURES = Path(__file__).parent / "fixtures"


def _paths(items):
    return sorted(item.src_path for item in items) + sorted(item.dst_path for item in items)


def test_primitive_change():
    diff = JsonDiff({"a": 1}, {"a": 2})
    assert len(diff.objects_changed) == 1
    assert len(diff.objects_added) == 0
    assert len(diff.objects_removed) == 0
    ch = diff.objects_changed[0]
    assert ch.src_path == "root['a']"
    assert ch.old_value == 1
    assert ch.new_value == 2


def test_key_added_and_removed():
    diff = JsonDiff({"a": 1, "b": 2}, {"a": 1, "c": 3})
    assert len(diff.objects_added) == 1
    assert len(diff.objects_removed) == 1
    assert diff.objects_added[0].value == {"c": 3}
    assert diff.objects_removed[0].value == {"b": 2}


def test_none_value_not_treated_as_missing():
    """Regression: original code treated ``None`` values as missing keys via d.get(k, None)."""
    diff = JsonDiff({"a": None}, {"a": None})
    assert diff.objects_added == []
    assert diff.objects_removed == []
    assert diff.objects_changed == []


def test_nested_dict():
    diff = JsonDiff(
        {"u": {"name": "a", "age": 1}},
        {"u": {"name": "b", "age": 1}},
    )
    assert len(diff.objects_changed) == 1
    assert diff.objects_changed[0].src_path == "root['u']['name']"


def test_unordered_list_primitives():
    """Equivalent of deepdiff(ignore_order=True) for primitives."""
    diff = JsonDiff({"x": [1, 2, 3]}, {"x": [3, 2, 4]})
    # 1 and 4 differ; 2 and 3 are common
    removed_vals = {item.value for item in diff.objects_removed}
    added_vals = {item.value for item in diff.objects_added}
    assert removed_vals == {1}
    assert added_vals == {4}


def test_unordered_list_duplicates_are_tracked_as_multiset():
    """[1, 1, 2] vs [1, 2, 2] should report one removed 1 and one added 2."""
    diff = JsonDiff({"x": [1, 1, 2]}, {"x": [1, 2, 2]})
    removed_vals = [item.value for item in diff.objects_removed]
    added_vals = [item.value for item in diff.objects_added]
    assert removed_vals == [1]
    assert added_vals == [2]


def test_list_with_identifier():
    a = [{"id": 1, "v": "a"}, {"id": 2, "v": "b"}]
    b = [{"id": 1, "v": "a"}, {"id": 2, "v": "B"}, {"id": 3, "v": "c"}]
    ident = ListIdentifier(parent_path="root", id_key_name="id")
    diff = JsonDiff(a, b, identifiers_list=[ident])
    assert len(diff.objects_changed) == 1
    assert len(diff.objects_added) == 1
    assert len(diff.objects_removed) == 0
    assert diff.objects_changed[0].old_value == "b"
    assert diff.objects_changed[0].new_value == "B"
    assert diff.objects_added[0].value == {"id": 3, "v": "c"}


def test_readable_format_callback():
    a = [{"id": 1, "v": "a"}]
    b = [{"id": 1, "v": "A"}]
    ident = ListIdentifier(
        parent_path="root",
        id_key_name="id",
        get_identifier_value_func=lambda obj: f"user-{obj['id']}",
    )
    diff = JsonDiff(a, b, identifiers_list=[ident])
    assert diff.objects_changed[0].readable_id_value == "user-1"


def test_included_paths_filter():
    diff = JsonDiff(
        {"keep": 1, "drop": 2},
        {"keep": 10, "drop": 20},
        included_paths=["keep"],
    )
    assert len(diff.objects_changed) == 1
    assert diff.objects_changed[0].src_path == "root['keep']"


def test_excluded_paths_filter():
    diff = JsonDiff(
        {"keep": 1, "skip": 2},
        {"keep": 10, "skip": 20},
        excluded_paths=["root['skip']"],
    )
    assert len(diff.objects_changed) == 1
    assert diff.objects_changed[0].src_path == "root['keep']"


def test_from_files_matches_fixture_example():
    diff = JsonDiff.from_files(
        FIXTURES / "simple_a.json",
        FIXTURES / "simple_b.json",
        identifiers_list=[ListIdentifier(parent_path="root['users']", id_key_name="id")],
    )
    # Fixture expectations:
    #   - version: "1.0.0" -> "1.1.0"                         (1 change)
    #   - tags: "beta" removed                                (1 removal)
    #   - users[id=2].role: "editor" -> "owner"               (1 change)
    #   - users id=3 (Carol) removed, users id=4 (Dan) added  (1 add + 1 remove)
    assert len(diff.objects_changed) == 2
    assert len(diff.objects_removed) == 2
    assert len(diff.objects_added) == 1


def test_repr_and_str():
    diff = JsonDiff({"a": 1}, {"a": 2})
    assert "changed=1" in repr(diff)
    assert "added=0" in repr(diff)
    s = str(diff)
    assert "Changed Objects" in s


def test_empty_dicts():
    diff = JsonDiff({}, {})
    assert diff.objects_changed == []
    assert diff.objects_added == []
    assert diff.objects_removed == []


def test_line_numbers_populated():
    diff = JsonDiff({"a": 1, "b": 2}, {"a": 1, "b": 99})
    assert diff.objects_changed[0].src_path_line_number > 0
    assert diff.objects_changed[0].dst_path_line_number > 0
