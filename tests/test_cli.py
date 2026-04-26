"""Tests for the command-line interface."""
from __future__ import annotations

import json
from pathlib import Path


from jsondiffhtml.cli import main


def _write(path: Path, data) -> None:
    path.write_text(json.dumps(data), encoding="utf-8")


def test_cli_basic_run(tmp_path, capsys):
    a = tmp_path / "a.json"
    b = tmp_path / "b.json"
    out = tmp_path / "report.html"
    _write(a, {"k": 1})
    _write(b, {"k": 2})

    rc = main([str(a), str(b), "-o", str(out)])
    assert rc == 0
    assert out.exists()
    captured = capsys.readouterr()
    assert "changed: 1" in captured.out


def test_cli_exclude_filter(tmp_path):
    a = tmp_path / "a.json"
    b = tmp_path / "b.json"
    out = tmp_path / "report.html"
    _write(a, {"keep": 1, "skip": 2})
    _write(b, {"keep": 10, "skip": 20})

    rc = main([str(a), str(b), "-o", str(out), "--exclude-path", "root['skip']"])
    assert rc == 0
    html = out.read_text(encoding="utf-8")
    # Paths are HTML-escaped in output (single quotes -> &#x27;)
    assert "root[&#x27;keep&#x27;]" in html
    assert "root[&#x27;skip&#x27;]" not in html


def test_cli_custom_theme(tmp_path):
    a = tmp_path / "a.json"
    b = tmp_path / "b.json"
    out = tmp_path / "report.html"
    _write(a, {"k": 1})
    _write(b, {"k": 2})

    rc = main([
        str(a), str(b), "-o", str(out),
        "--title", "Custom Title",
        "--primary-color", "#e91e63",
        "--flat",
    ])
    assert rc == 0
    html = out.read_text(encoding="utf-8")
    assert "Custom Title" in html
    assert "#e91e63" in html
