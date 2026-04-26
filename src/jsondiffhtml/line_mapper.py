"""Map JSON paths (e.g. ``root['foo']['bar'][2]``) back to line numbers in the indented JSON source."""
from __future__ import annotations

import json
import logging
from typing import Any

logger = logging.getLogger(__name__)


class JsonPathLineNumberMapper:
    """Build a mapping from JSON path strings to 1-indexed line numbers.

    The mapper re-formats the given data with ``json.dumps(indent=2)`` and walks the
    resulting text to associate each reachable path with the line where it appears.
    Line lookups are O(log n) via binary search on precomputed line starts.
    """

    def __init__(self, json_data: Any) -> None:
        self.json_text: str = json.dumps(json_data, indent=2, ensure_ascii=False)
        self.data: Any = json_data
        self.path_to_line: dict[str, int] = {}
        self.line_starts: list[int] = self._compute_line_starts()
        self._build_mapping()

    def _compute_line_starts(self) -> list[int]:
        line_starts = [0]
        for i, char in enumerate(self.json_text):
            if char == "\n":
                line_starts.append(i + 1)
        return line_starts

    def _get_line_number(self, char_pos: int) -> int:
        if char_pos < 0 or char_pos >= len(self.json_text):
            return -1

        left, right = 0, len(self.line_starts) - 1
        while left <= right:
            mid = (left + right) // 2
            if mid == len(self.line_starts) - 1 or (
                self.line_starts[mid] <= char_pos < self.line_starts[mid + 1]
            ):
                return mid + 1
            elif char_pos < self.line_starts[mid]:
                right = mid - 1
            else:
                left = mid + 1
        return 1

    def _build_mapping(self) -> None:
        self.path_to_line["root"] = 1
        self._map_object(self.data, "root", 0)

    def _map_object(self, obj: Any, path: str, start_pos: int) -> int:
        if path not in self.path_to_line:
            line_num = self._get_line_number(start_pos)
            self.path_to_line[path] = line_num
            logger.debug("path %s -> line %d", path, line_num)

        if isinstance(obj, dict):
            brace_pos = self.json_text.find("{", start_pos)
            if brace_pos >= 0:
                pos = brace_pos + 1
                for key, value in obj.items():
                    key_str = json.dumps(key, ensure_ascii=False)
                    key_pos = self.json_text.find(key_str, pos)

                    if key_pos >= 0:
                        child_path = f"{path}['{key}']"
                        self.path_to_line[child_path] = self._get_line_number(key_pos)
                        logger.debug("path %s -> line %d", child_path, self.path_to_line[child_path])

                        colon_pos = self.json_text.find(":", key_pos + len(key_str))
                        if colon_pos >= 0:
                            value_pos = colon_pos + 1
                            while value_pos < len(self.json_text) and self.json_text[value_pos].isspace():
                                value_pos += 1
                            pos = self._map_object(value, child_path, value_pos)
                        else:
                            pos = key_pos + len(key_str)
                    else:
                        child_path = f"{path}['{key}']"
                        self.path_to_line[child_path] = self.path_to_line[path]
                        self._map_object(value, child_path, pos)

                closing_pos = self.json_text.find("}", pos)
                return closing_pos + 1 if closing_pos >= 0 else pos

        elif isinstance(obj, list):
            bracket_pos = self.json_text.find("[", start_pos)
            if bracket_pos >= 0:
                pos = bracket_pos + 1
                for i, item in enumerate(obj):
                    while pos < len(self.json_text) and self.json_text[pos].isspace():
                        pos += 1
                    child_path = f"{path}[{i}]"
                    self.path_to_line[child_path] = self._get_line_number(pos)
                    pos = self._map_object(item, child_path, pos)
                    if pos < len(self.json_text) and self.json_text[pos] == ",":
                        pos += 1

                closing_pos = self.json_text.find("]", pos)
                return closing_pos + 1 if closing_pos >= 0 else pos

        else:
            value_str = json.dumps(obj, ensure_ascii=False)
            value_pos = self.json_text.find(value_str, start_pos)
            if value_pos >= 0:
                return value_pos + len(value_str)

        return start_pos

    def get_line_number(self, path: str) -> int:
        """Return the 1-indexed line number for ``path``, or -1 if unmapped."""
        return self.path_to_line.get(path, -1)
