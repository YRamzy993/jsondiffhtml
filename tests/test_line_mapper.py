"""Tests for JsonPathLineNumberMapper."""
from __future__ import annotations

from jsondiffhtml.line_mapper import JsonPathLineNumberMapper


def test_root_is_line_1():
    m = JsonPathLineNumberMapper({"a": 1})
    assert m.get_line_number("root") == 1


def test_dict_keys_on_successive_lines():
    data = {"a": 1, "b": 2, "c": 3}
    m = JsonPathLineNumberMapper(data)
    # Pretty printed output:
    # {
    #   "a": 1,
    #   "b": 2,
    #   "c": 3
    # }
    assert m.get_line_number("root['a']") == 2
    assert m.get_line_number("root['b']") == 3
    assert m.get_line_number("root['c']") == 4


def test_nested_list_items():
    data = {"xs": [10, 20, 30]}
    m = JsonPathLineNumberMapper(data)
    assert m.get_line_number("root['xs'][0]") >= 2
    assert m.get_line_number("root['xs'][2]") > m.get_line_number("root['xs'][0]")


def test_unknown_path_returns_minus_one():
    m = JsonPathLineNumberMapper({"a": 1})
    assert m.get_line_number("root['missing']") == -1


def test_deeply_nested():
    m = JsonPathLineNumberMapper({"a": {"b": {"c": 42}}})
    assert m.get_line_number("root['a']['b']['c']") > 1
